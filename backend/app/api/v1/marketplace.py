from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import secrets
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.api.v1.auth import require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import AccountStatus, CartItem, CustomerAddress, DogWalkerAvailability, DogWalkerBooking, DogWalkerProfile, MarketplaceVerificationStatus, Pet, Product, ProductCategory, ProductImage, ShopOrder, ShopOrderItem, User, UserRole

shop = APIRouter(prefix="/shop", tags=["shop"])
walker = APIRouter(prefix="/dog-walkers", tags=["dog walkers"])
customer = APIRouter(prefix="/customers", tags=["customer addresses"])
admin = APIRouter(prefix="/admin/marketplace", tags=["marketplace administration"])

class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    parent_id: int | None = None
class CategoryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    parent_id: int | None = None
class ProductIn(BaseModel):
    category_id: int
    name: str = Field(min_length=1, max_length=180)
    price: Decimal = Field(gt=0)
    description: str | None = Field(default=None, max_length=4000)
    stock_quantity: int = Field(default=0, ge=0)
    is_active: bool = True
class ProductUpdate(BaseModel):
    category_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=180)
    price: Decimal | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, max_length=4000)
    stock_quantity: int | None = Field(default=None, ge=0)
    is_active: bool | None = None
class CartItemIn(BaseModel):
    product_id: int
    quantity: int = Field(ge=1, le=99)
class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=99)
class CheckoutIn(BaseModel):
    shipping_address: str = Field(min_length=5, max_length=1000)
class AddressIn(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    address: str = Field(min_length=5, max_length=600)
    postal_code: str | None = Field(default=None, max_length=20)
class WalkerProfileIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    phone_number: str | None = Field(default=None, max_length=32)
    biography: str | None = Field(default=None, max_length=4000)
    service_area: str | None = Field(default=None, max_length=240)
class AvailabilityIn(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start_time: time
    end_time: time
    capacity: int = Field(default=4, ge=1, le=100)
class BookingIn(BaseModel):
    walker_id: int
    address_id: int
    booking_date: date
    start_time: time | None = None
    start_times: list[time] = Field(default_factory=list, max_length=24)
    pet_ids: list[int] = Field(default_factory=list, min_length=1, max_length=100)
    customer_note: str | None = Field(default=None, max_length=2000)

    @property
    def requested_times(self) -> list[time]:
        return self.start_times or ([self.start_time] if self.start_time else [])

def _category(c: ProductCategory) -> dict:
    return {"id": c.id, "name": c.name, "parent_id": c.parent_id}
def _product(p: Product, c: ProductCategory, db: Session | None = None) -> dict:
    images = [] if db is None else [image.image_url for image in db.scalars(select(ProductImage).where(ProductImage.product_id == p.id).order_by(ProductImage.is_primary.desc(), ProductImage.sort_order, ProductImage.id)).all()]
    return {"id": p.id, "name": p.name, "price": p.price, "description": p.description, "category_id": c.id, "category_name": c.name, "stock_quantity": p.stock_quantity, "is_active": p.is_active, "is_available": p.is_active and p.stock_quantity > 0, "images": images}

def _check_shop_manager(user: User) -> None:
    if user.role == UserRole.pet_shop_manager and user.account_status != AccountStatus.active:
        raise HTTPException(403, "حساب فروشگاه هنوز توسط ادمین تأیید نشده است")

def _category_ids(db: Session, category_id: int) -> list[int]:
    ids = [category_id]
    index = 0
    while index < len(ids):
        ids.extend(db.scalars(select(ProductCategory.id).where(ProductCategory.parent_id == ids[index])).all())
        index += 1
    return ids

def _store_product_image(content: bytes, content_type: str | None, settings: Settings) -> str:
    extensions = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
    extension = extensions.get(content_type or "")
    if not extension:
        raise HTTPException(415, "فرمت تصویر باید JPG، PNG یا WebP باشد")
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "حجم تصویر نباید بیشتر از ۵ مگابایت باشد")
    directory = Path(settings.upload_dir) / "products"
    directory.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_urlsafe(18)}.{extension}"
    (directory / filename).write_bytes(content)
    return f"/media/products/{filename}"

@shop.get("")
def public_shop(db: Session = Depends(get_db)):
    rows = db.execute(select(Product, ProductCategory).join(ProductCategory, Product.category_id == ProductCategory.id).where(Product.is_active.is_(True), Product.stock_quantity > 0).order_by(Product.created_at.desc())).all()
    return {"categories": [_category(c) for c in db.scalars(select(ProductCategory).order_by(ProductCategory.name)).all()], "products": [_product(p, c, db) for p, c in rows]}

@shop.get("/manage")
def manage_shop(user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    _check_shop_manager(user)
    rows = db.execute(select(Product, ProductCategory).join(ProductCategory, Product.category_id == ProductCategory.id).order_by(Product.created_at.desc())).all()
    return {"categories": [_category(c) for c in db.scalars(select(ProductCategory).order_by(ProductCategory.name)).all()], "products": [_product(p, c, db) for p, c in rows]}

@shop.post("/categories")
def create_category(payload: CategoryIn, user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    _check_shop_manager(user)
    if payload.parent_id and not db.get(ProductCategory, payload.parent_id): raise HTTPException(404, "طبقه اصلی پیدا نشد")
    item = ProductCategory(**payload.model_dump()); db.add(item); db.commit(); db.refresh(item); return _category(item)

@shop.patch("/categories/{category_id}")
def update_category(category_id: int, payload: CategoryUpdate, user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    _check_shop_manager(user)
    item = db.get(ProductCategory, category_id)
    if not item: raise HTTPException(404, "طبقه پیدا نشد")
    if payload.parent_id == category_id: raise HTTPException(422, "طبقه نمی‌تواند زیرمجموعه خودش باشد")
    if payload.parent_id is not None:
        if not db.get(ProductCategory, payload.parent_id): raise HTTPException(404, "طبقه بالادستی پیدا نشد")
        if category_id in _category_ids(db, payload.parent_id): raise HTTPException(422, "چرخه در طبقه‌بندی مجاز نیست")
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(item, key, value)
    db.commit(); db.refresh(item); return _category(item)

@shop.delete("/categories/{category_id}", status_code=204)
def delete_category(category_id: int, user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    _check_shop_manager(user)
    item = db.get(ProductCategory, category_id)
    if not item: raise HTTPException(404, "طبقه پیدا نشد")
    ids = _category_ids(db, category_id)
    product_ids = db.scalars(select(Product.id).where(Product.category_id.in_(ids))).all()
    purchased = db.scalar(select(ShopOrderItem.id).join(ShopOrder, ShopOrder.id == ShopOrderItem.order_id).where(ShopOrderItem.product_id.in_(product_ids), ShopOrder.status.in_(["paid", "processing", "completed"])))
    if purchased: raise HTTPException(409, "این طبقه محصول خریداری‌شده دارد و قابل حذف نیست")
    for product in db.scalars(select(Product).where(Product.category_id.in_(ids))).all(): db.delete(product)
    for category in db.scalars(select(ProductCategory).where(ProductCategory.id.in_(ids)).order_by(ProductCategory.id.desc())).all(): db.delete(category)
    db.commit()

@shop.post("/products")
def create_product(payload: ProductIn, user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    _check_shop_manager(user)
    category = db.get(ProductCategory, payload.category_id)
    if not category: raise HTTPException(404, "طبقه محصول پیدا نشد")
    item = Product(**payload.model_dump(), created_by_user_id=user.id); db.add(item); db.commit(); db.refresh(item); return _product(item, category, db)

@shop.patch("/products/{product_id}")
def update_product(product_id: int, payload: ProductUpdate, user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    _check_shop_manager(user)
    item = db.get(Product, product_id)
    if not item: raise HTTPException(404, "محصول پیدا نشد")
    values = payload.model_dump(exclude_unset=True)
    if "category_id" in values and not db.get(ProductCategory, values["category_id"]): raise HTTPException(404, "طبقه محصول پیدا نشد")
    for key, value in values.items(): setattr(item, key, value)
    db.commit(); db.refresh(item); category = db.get(ProductCategory, item.category_id); return _product(item, category, db)

@shop.delete("/products/{product_id}", status_code=204)
def delete_product(product_id: int, user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    _check_shop_manager(user)
    item = db.get(Product, product_id)
    if not item: raise HTTPException(404, "محصول پیدا نشد")
    purchased = db.scalar(select(ShopOrderItem.id).join(ShopOrder, ShopOrder.id == ShopOrderItem.order_id).where(ShopOrderItem.product_id == product_id, ShopOrder.status.in_(["paid", "processing", "completed"])))
    if purchased: raise HTTPException(409, "این محصول خریداری شده و فقط می‌توان آن را ناموجود کرد")
    db.delete(item); db.commit()

@shop.post("/products/{product_id}/images")
async def upload_product_image(product_id: int, image: UploadFile = File(...), is_primary: bool = Form(False), user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    _check_shop_manager(user)
    product = db.get(Product, product_id)
    if not product: raise HTTPException(404, "محصول پیدا نشد")
    images = list(db.scalars(select(ProductImage).where(ProductImage.product_id == product_id).order_by(ProductImage.sort_order, ProductImage.id)).all())
    if is_primary and any(image_item.is_primary for image_item in images):
        for image_item in images: image_item.is_primary = False
    elif not is_primary and sum(not image_item.is_primary for image_item in images) >= 3:
        raise HTTPException(422, "هر محصول حداکثر سه تصویر فرعی می‌تواند داشته باشد")
    if not is_primary and not images: is_primary = True
    content = await image.read()
    item = ProductImage(product_id=product_id, image_url=_store_product_image(content, image.content_type, settings), is_primary=is_primary, sort_order=len(images))
    db.add(item); db.commit(); db.refresh(item); return {"id": item.id, "image_url": item.image_url, "is_primary": item.is_primary}

@shop.delete("/products/{product_id}/images/{image_id}", status_code=204)
def delete_product_image(product_id: int, image_id: int, user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    _check_shop_manager(user)
    item = db.scalar(select(ProductImage).where(ProductImage.id == image_id, ProductImage.product_id == product_id))
    if not item: raise HTTPException(404, "تصویر پیدا نشد")
    db.delete(item); db.commit()

def _cart_response(db: Session, user_id: int) -> dict:
    rows = db.execute(select(CartItem, Product, ProductCategory).join(Product, CartItem.product_id == Product.id).join(ProductCategory, Product.category_id == ProductCategory.id).where(CartItem.customer_id == user_id).order_by(CartItem.created_at)).all()
    items = []
    total = Decimal("0")
    for cart_item, product, category in rows:
        line_total = product.price * cart_item.quantity
        total += line_total
        items.append({"id": cart_item.id, "product_id": product.id, "quantity": cart_item.quantity, "line_total": line_total, "product": _product(product, category, db)})
    return {"items": items, "total_amount": total}

@shop.get("/cart")
def get_cart(user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    return _cart_response(db, user.id)

@shop.post("/cart/items")
def add_cart_item(payload: CartItemIn, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    product = db.get(Product, payload.product_id)
    if not product or not product.is_active: raise HTTPException(404, "محصول پیدا نشد")
    item = db.scalar(select(CartItem).where(CartItem.customer_id == user.id, CartItem.product_id == product.id))
    new_quantity = payload.quantity + (item.quantity if item else 0)
    if new_quantity > product.stock_quantity: raise HTTPException(409, "تعداد انتخاب‌شده بیشتر از موجودی است")
    if item: item.quantity = new_quantity
    else: db.add(CartItem(customer_id=user.id, product_id=product.id, quantity=payload.quantity))
    db.commit(); return _cart_response(db, user.id)

@shop.patch("/cart/items/{product_id}")
def update_cart_item(product_id: int, payload: CartItemUpdate, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    item = db.scalar(select(CartItem).where(CartItem.customer_id == user.id, CartItem.product_id == product_id))
    product = db.get(Product, product_id)
    if not item or not product: raise HTTPException(404, "آیتم سبد خرید پیدا نشد")
    if payload.quantity > product.stock_quantity: raise HTTPException(409, "تعداد انتخاب‌شده بیشتر از موجودی است")
    item.quantity = payload.quantity; db.commit(); return _cart_response(db, user.id)

@shop.delete("/cart/items/{product_id}", status_code=204)
def delete_cart_item(product_id: int, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    item = db.scalar(select(CartItem).where(CartItem.customer_id == user.id, CartItem.product_id == product_id))
    if item: db.delete(item); db.commit()

@shop.post("/checkout")
def checkout(payload: CheckoutIn, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    rows = db.execute(select(CartItem, Product).join(Product, CartItem.product_id == Product.id).where(CartItem.customer_id == user.id)).all()
    if not rows: raise HTTPException(422, "سبد خرید خالی است")
    total = Decimal("0")
    order = ShopOrder(customer_id=user.id, shipping_address=payload.shipping_address, total_amount=0)
    db.add(order); db.flush()
    for cart_item, product in rows:
        if not product.is_active or cart_item.quantity > product.stock_quantity: raise HTTPException(409, f"موجودی محصول «{product.name}» کافی نیست")
        total += product.price * cart_item.quantity
        db.add(ShopOrderItem(order_id=order.id, product_id=product.id, product_name=product.name, unit_price=product.price, quantity=cart_item.quantity))
    order.total_amount = total
    db.commit(); db.refresh(order)
    return {"id": order.id, "status": order.status, "total_amount": order.total_amount, "shipping_address": order.shipping_address}

@shop.get("/orders")
def list_orders(user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    return db.scalars(select(ShopOrder).where(ShopOrder.customer_id == user.id).order_by(ShopOrder.created_at.desc())).all()

@shop.post("/orders/{order_id}/pay")
def pay_order(order_id: int, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    order = db.scalar(select(ShopOrder).where(ShopOrder.id == order_id, ShopOrder.customer_id == user.id))
    if not order: raise HTTPException(404, "سفارش پیدا نشد")
    if order.status != "pending_payment": raise HTTPException(409, "این سفارش قابل پرداخت نیست")
    items = list(db.scalars(select(ShopOrderItem).where(ShopOrderItem.order_id == order.id)).all())
    for item in items:
        product = db.get(Product, item.product_id)
        if not product or not product.is_active or product.stock_quantity < item.quantity: raise HTTPException(409, f"موجودی محصول «{item.product_name}» کافی نیست")
    for item in items:
        product = db.get(Product, item.product_id); product.stock_quantity -= item.quantity
        if product.stock_quantity == 0: product.is_active = False
        cart_item = db.scalar(select(CartItem).where(CartItem.customer_id == user.id, CartItem.product_id == item.product_id))
        if cart_item: db.delete(cart_item)
    order.status = "paid"; db.commit(); db.refresh(order); return order

@customer.get("/me/addresses")
def list_addresses(user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    return db.scalars(select(CustomerAddress).where(CustomerAddress.customer_id == user.id).order_by(CustomerAddress.created_at.desc())).all()

@customer.post("/me/addresses")
def add_address(payload: AddressIn, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    item = CustomerAddress(customer_id=user.id, **payload.model_dump()); db.add(item); db.commit(); db.refresh(item); return item

@walker.get("")
def list_walkers(db: Session = Depends(get_db)):
    profiles = db.scalars(select(DogWalkerProfile).where(DogWalkerProfile.is_public.is_(True), DogWalkerProfile.verification_status == MarketplaceVerificationStatus.approved)).all()
    return [{**{k: getattr(p, k) for k in ("id", "full_name", "phone_number", "biography", "service_area", "photo_url")}, "customer_count": db.scalar(select(func.count(func.distinct(DogWalkerBooking.customer_id))).where(DogWalkerBooking.dog_walker_profile_id == p.id, DogWalkerBooking.status.in_(["pending", "confirmed"]))) or 0} for p in profiles]

@walker.get("/{walker_id:int}/availability")
def public_walker_availability(walker_id: int, db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.id == walker_id, DogWalkerProfile.is_public.is_(True), DogWalkerProfile.verification_status == MarketplaceVerificationStatus.approved))
    if not profile: raise HTTPException(404, "dog walker پیدا نشد")
    availability = list(db.scalars(select(DogWalkerAvailability).where(DogWalkerAvailability.dog_walker_profile_id == walker_id, DogWalkerAvailability.is_active.is_(True)).order_by(DogWalkerAvailability.weekday, DogWalkerAvailability.start_time)).all())
    today = date.today()
    current_weekday = (today.weekday() + 2) % 7
    result = []
    for slot in availability:
        days_until = (slot.weekday - current_weekday) % 7
        booking_date = today + timedelta(days=days_until)
        bookings = db.scalars(
            select(DogWalkerBooking).where(
                DogWalkerBooking.dog_walker_profile_id == walker_id,
                DogWalkerBooking.booking_date == booking_date,
                DogWalkerBooking.start_at == datetime.combine(booking_date, slot.start_time, tzinfo=timezone.utc),
                DogWalkerBooking.status.in_(["pending", "confirmed"]),
            )
        ).all()
        booked_pets = sum(len(item.pet_ids or []) for item in bookings)
        remaining = max(slot.capacity - booked_pets, 0)
        if remaining:
            result.append({
                "id": slot.id,
                "weekday": slot.weekday,
                "start_time": slot.start_time,
                "end_time": slot.end_time,
                "capacity": slot.capacity,
                "booked_pets": booked_pets,
                "remaining_capacity": remaining,
                "booking_date": booking_date,
                "is_active": slot.is_active,
            })
    return result

@walker.get("/me")
def get_my_walker(user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    item = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not item: raise HTTPException(404, "پروفایل dog walker پیدا نشد")
    return item

@walker.put("/me")
def save_my_walker(payload: WalkerProfileIn, user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    item = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not item: item = DogWalkerProfile(user_id=user.id, **payload.model_dump()); db.add(item)
    else:
        for key, value in payload.model_dump().items(): setattr(item, key, value)
    db.commit(); db.refresh(item); return item

@walker.post("/me/photo")
async def upload_walker_photo(photo: UploadFile = File(...), user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db), settings: Settings = Depends(get_settings)):
    item = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not item: raise HTTPException(404, "ابتدا پروفایل را تکمیل کنید")
    if photo.content_type not in {"image/jpeg", "image/png", "image/webp"}: raise HTTPException(415, "تصویر باید JPG، PNG یا WebP باشد")
    content = await photo.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024: raise HTTPException(413, "حجم تصویر نباید بیشتر از ۵ مگابایت باشد")
    extension = {"image/jpeg":"jpg", "image/png":"png", "image/webp":"webp"}[photo.content_type]
    directory = Path(settings.upload_dir) / "dog_walkers"; directory.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_urlsafe(18)}.{extension}"; (directory / filename).write_bytes(content)
    item.photo_url = f"/media/dog_walkers/{filename}"; db.commit(); db.refresh(item); return item

@walker.get("/me/availability")
def my_availability(user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not profile: raise HTTPException(404, "ابتدا پروفایل را تکمیل کنید")
    return db.scalars(select(DogWalkerAvailability).where(DogWalkerAvailability.dog_walker_profile_id == profile.id)).all()

@walker.put("/me/availability")
def save_availability(items: list[AvailabilityIn], user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not profile: raise HTTPException(404, "ابتدا پروفایل را تکمیل کنید")
    db.query(DogWalkerAvailability).filter(DogWalkerAvailability.dog_walker_profile_id == profile.id).delete()
    seen = set()
    for item in items:
        start_datetime = datetime.combine(date.today(), item.start_time)
        end_datetime = datetime.combine(date.today(), item.end_time)
        if item.start_time.minute or item.start_time.second or item.start_time < time(9) or item.start_time.hour > 18 or item.end_time > time(20) or end_datetime - start_datetime != timedelta(hours=2):
            raise HTTPException(422, "سانس‌ها باید دو ساعته و در بازه ۹ صبح تا ۸ شب باشند")
        key = (item.weekday, item.start_time)
        if key in seen:
            raise HTTPException(422, "یک سانس را دوبار انتخاب نکنید")
        seen.add(key)
        db.add(DogWalkerAvailability(dog_walker_profile_id=profile.id, start_time=item.start_time, end_time=item.end_time, capacity=item.capacity))
    db.commit(); return my_availability(user, db)

@walker.get("/me/bookings")
def my_walker_bookings(user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not profile: raise HTTPException(404, "ابتدا پروفایل را تکمیل کنید")
    return list(db.scalars(select(DogWalkerBooking).where(DogWalkerBooking.dog_walker_profile_id == profile.id).order_by(DogWalkerBooking.start_at.desc())).all())

@walker.post("/bookings")
def book_walker(payload: BookingIn, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.id == payload.walker_id, DogWalkerProfile.is_public.is_(True), DogWalkerProfile.verification_status == MarketplaceVerificationStatus.approved))
    address = db.scalar(select(CustomerAddress).where(CustomerAddress.id == payload.address_id, CustomerAddress.customer_id == user.id))
    if not profile or not address: raise HTTPException(404, "dog walker یا آدرس پیدا نشد")
    pets = list(db.scalars(select(Pet).where(Pet.id.in_(payload.pet_ids), Pet.owner_id == user.id)).all())
    if len(pets) != len(set(payload.pet_ids)): raise HTTPException(404, "یکی از پت‌های انتخاب‌شده پیدا نشد")
    requested_times = payload.requested_times
    if not requested_times: raise HTTPException(422, "حداقل یک سانس را انتخاب کنید")
    if len(set(requested_times)) != len(requested_times): raise HTTPException(422, "یک سانس را دوبار انتخاب نکنید")
    created = []
    persian_weekday = (payload.booking_date.weekday() + 2) % 7
    for selected_time in requested_times:
        start = datetime.combine(payload.booking_date, selected_time, tzinfo=timezone.utc); end = start + timedelta(hours=2)
        slot_end_time = (datetime.combine(payload.booking_date, selected_time) + timedelta(hours=2)).time()
        available = db.scalar(select(DogWalkerAvailability).where(DogWalkerAvailability.dog_walker_profile_id == profile.id, DogWalkerAvailability.weekday == persian_weekday, DogWalkerAvailability.start_time == selected_time, DogWalkerAvailability.end_time == slot_end_time, DogWalkerAvailability.is_active.is_(True)).with_for_update())
        if not available: raise HTTPException(409, f"سانس {selected_time.strftime('%H:%M')} در برنامه dog walker آزاد نیست")
        existing = db.scalars(select(DogWalkerBooking).where(DogWalkerBooking.dog_walker_profile_id == profile.id, DogWalkerBooking.booking_date == payload.booking_date, DogWalkerBooking.start_at == start, DogWalkerBooking.status.in_(["pending", "confirmed"]))).all()
        booked_pets = sum(len(item.pet_ids or []) for item in existing)
        if booked_pets + len(set(payload.pet_ids)) > available.capacity:
            raise HTTPException(409, f"ظرفیت سانس {selected_time.strftime('%H:%M')} تکمیل شده است")
        created.append(DogWalkerBooking(dog_walker_profile_id=profile.id, customer_id=user.id, address_id=address.id, booking_date=payload.booking_date, start_at=start, end_at=end, pet_ids=list(dict.fromkeys(payload.pet_ids)), customer_note=payload.customer_note, total_amount=Decimal("400000")))
    db.add_all(created); db.commit()
    for item in created: db.refresh(item)
    return created

@admin.get("/dog-walkers")
def admin_walkers(_: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    return db.scalars(select(DogWalkerProfile).order_by(DogWalkerProfile.created_at.desc())).all()

@admin.get("/dog-walker-bookings")
def admin_walker_bookings(_: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    return list(db.scalars(select(DogWalkerBooking).order_by(DogWalkerBooking.start_at.desc())).all())

@admin.post("/dog-walkers/{profile_id}/{decision}")
def review_walker(profile_id: int, decision: str, _: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    item = db.get(DogWalkerProfile, profile_id)
    if not item or decision not in ("approve", "reject"): raise HTTPException(404, "درخواست پیدا نشد")
    item.verification_status = MarketplaceVerificationStatus.approved if decision == "approve" else MarketplaceVerificationStatus.rejected
    item.is_public = decision == "approve"; owner = db.get(User, item.user_id); owner.account_status = AccountStatus.active if decision == "approve" else AccountStatus.disabled
    db.commit(); db.refresh(item); return item

@admin.get("/shop-managers")
def admin_shop_managers(_: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    return db.scalars(select(User).where(User.role == UserRole.pet_shop_manager).order_by(User.created_at.desc())).all()

@admin.post("/shop-managers/{user_id}/{decision}")
def review_shop_manager(user_id: int, decision: str, _: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    item = db.scalar(select(User).where(User.id == user_id, User.role == UserRole.pet_shop_manager))
    if not item or decision not in ("approve", "reject"): raise HTTPException(404, "درخواست متصدی فروشگاه پیدا نشد")
    item.account_status = AccountStatus.active if decision == "approve" else AccountStatus.disabled
    db.commit(); db.refresh(item); return item
