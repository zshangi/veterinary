from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import secrets
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.api.v1.auth import require_roles
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.models import AccountStatus, CartItem, CustomerAddress, CustomerProfile, DogWalkerAvailability, DogWalkerBooking, DogWalkerProfile, MarketplaceVerificationStatus, Pet, Product, ProductCategory, ProductImage, ShopOrder, ShopOrderItem, User, UserRole

shop = APIRouter(prefix="/shop", tags=["shop"])
walker = APIRouter(prefix="/dog-walkers", tags=["dog walkers"])
customer = APIRouter(prefix="/customers", tags=["customer addresses"])
admin = APIRouter(prefix="/admin/marketplace", tags=["marketplace administration"])
DOG_WALKER_TIMEZONE = ZoneInfo("Asia/Tehran")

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
    date: date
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

def _walker_slot_start_utc(booking_date: date, start_time: time) -> datetime:
    return datetime.combine(booking_date, start_time, tzinfo=DOG_WALKER_TIMEZONE).astimezone(timezone.utc)

def _category(c: ProductCategory) -> dict:
    return {"id": c.id, "name": c.name, "parent_id": c.parent_id}
def _product(p: Product, c: ProductCategory, db: Session | None = None) -> dict:
    images = [] if db is None else [image.image_url for image in db.scalars(select(ProductImage).where(ProductImage.product_id == p.id).order_by(ProductImage.is_primary.desc(), ProductImage.sort_order, ProductImage.id)).all()]
    return {"id": p.id, "name": p.name, "price": p.price, "description": p.description, "category_id": c.id, "category_name": c.name, "stock_quantity": p.stock_quantity, "is_active": p.is_active, "is_available": p.is_active and p.stock_quantity > 0, "images": images}

def _walker_availability_summary(item: DogWalkerAvailability, db: Session) -> dict:
    bookings = list(db.scalars(select(DogWalkerBooking).where(
        DogWalkerBooking.dog_walker_profile_id == item.dog_walker_profile_id,
        DogWalkerBooking.booking_date == item.availability_date,
        DogWalkerBooking.start_at == _walker_slot_start_utc(item.availability_date, item.start_time),
        DogWalkerBooking.status.in_(["pending", "confirmed"]),
    )).all()) if item.availability_date is not None else []
    booked_pets = sum(len(booking.pet_ids or []) for booking in bookings)
    return {
        "id": item.id,
        "date": item.availability_date,
        "start_time": item.start_time,
        "end_time": item.end_time,
        "capacity": item.capacity,
        "booked_pets": booked_pets,
        "booking_count": len(bookings),
        "remaining_capacity": max(item.capacity - booked_pets, 0),
        "is_active": item.is_active,
    }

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
    today = date.today()
    availability = list(db.scalars(select(DogWalkerAvailability).where(
        DogWalkerAvailability.dog_walker_profile_id == walker_id,
        DogWalkerAvailability.availability_date.is_not(None),
        DogWalkerAvailability.availability_date >= today,
        DogWalkerAvailability.is_active.is_(True),
    ).order_by(DogWalkerAvailability.availability_date, DogWalkerAvailability.start_time)).all())
    result = []
    for slot in availability:
        booking_date = slot.availability_date
        if booking_date is None:
            continue
        summary = _walker_availability_summary(slot, db)
        if summary["remaining_capacity"]:
            result.append(summary)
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
def my_availability(availability_date: date | None = Query(default=None, alias="date"), user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not profile: raise HTTPException(404, "ابتدا پروفایل را تکمیل کنید")
    query = select(DogWalkerAvailability).where(
        DogWalkerAvailability.dog_walker_profile_id == profile.id,
        DogWalkerAvailability.availability_date.is_not(None),
    )
    if availability_date is not None:
        query = query.where(DogWalkerAvailability.availability_date == availability_date)
    rows = db.scalars(query.order_by(DogWalkerAvailability.availability_date, DogWalkerAvailability.start_time)).all()
    return [_walker_availability_summary(item, db) for item in rows]

@walker.put("/me/availability")
def save_availability(items: list[AvailabilityIn], availability_date: date | None = Query(default=None, alias="date"), user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not profile: raise HTTPException(404, "ابتدا پروفایل را تکمیل کنید")
    dates = {availability_date} if availability_date is not None else {item.date for item in items}
    if not dates:
        raise HTTPException(422, "تاریخ سانس‌ها مشخص نشده است")
    if any(item.date not in dates for item in items):
        raise HTTPException(422, "تمام سانس‌ها باید برای همان تاریخ باشند")
    existing_rows = list(db.scalars(select(DogWalkerAvailability).where(
        DogWalkerAvailability.dog_walker_profile_id == profile.id,
        DogWalkerAvailability.availability_date.in_(dates),
    )).all())
    incoming_keys = {(item.date, item.start_time) for item in items}
    for existing in existing_rows:
        if (existing.availability_date, existing.start_time) not in incoming_keys:
            active_bookings = db.scalar(select(func.count(DogWalkerBooking.id)).where(
                DogWalkerBooking.dog_walker_profile_id == profile.id,
                DogWalkerBooking.booking_date == existing.availability_date,
                DogWalkerBooking.start_at == _walker_slot_start_utc(existing.availability_date, existing.start_time),
                DogWalkerBooking.status.in_(["pending", "confirmed"]),
            )) or 0
            if active_bookings:
                raise HTTPException(409, "سانسی که درخواست رزرو دارد قابل حذف نیست")
    db.query(DogWalkerAvailability).filter(
        DogWalkerAvailability.dog_walker_profile_id == profile.id,
        DogWalkerAvailability.availability_date.in_(dates),
    ).delete(synchronize_session=False)
    seen = set()
    for item in items:
        start_datetime = datetime.combine(date.today(), item.start_time)
        end_datetime = datetime.combine(date.today(), item.end_time)
        if item.date < date.today() or item.start_time.minute or item.start_time.second or item.start_time < time(9) or item.start_time.hour > 19 or item.end_time > time(20) or end_datetime - start_datetime != timedelta(hours=1):
            raise HTTPException(422, "سانس‌ها باید یک‌ساعته و در بازه ۹ صبح تا ۸ شب باشند")
        key = (item.date, item.start_time)
        if key in seen:
            raise HTTPException(422, "یک سانس را دوبار انتخاب نکنید")
        seen.add(key)
        db.add(DogWalkerAvailability(
            dog_walker_profile_id=profile.id,
            availability_date=item.date,
            weekday=(item.date.weekday() + 2) % 7,
            start_time=item.start_time,
            end_time=item.end_time,
            capacity=item.capacity,
        ))
    db.commit(); return my_availability(availability_date=next(iter(dates)), user=user, db=db)

@walker.delete("/me/availability/{availability_id}")
def delete_availability(availability_id: int, user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not profile: raise HTTPException(404, "ابتدا پروفایل را تکمیل کنید")
    item = db.scalar(select(DogWalkerAvailability).where(
        DogWalkerAvailability.id == availability_id,
        DogWalkerAvailability.dog_walker_profile_id == profile.id,
    ))
    if not item: raise HTTPException(404, "سانس پیدا نشد")
    if item.availability_date is None:
        raise HTTPException(409, "سانس‌های قدیمی هفتگی قابل حذف از این بخش نیستند")
    active_bookings = db.scalar(select(func.count(DogWalkerBooking.id)).where(
        DogWalkerBooking.dog_walker_profile_id == profile.id,
        DogWalkerBooking.booking_date == item.availability_date,
        DogWalkerBooking.start_at == _walker_slot_start_utc(item.availability_date, item.start_time),
        DogWalkerBooking.status.in_(["pending", "confirmed"]),
    )) or 0
    if active_bookings:
        raise HTTPException(409, "این سانس درخواست رزرو دارد و قابل حذف نیست")
    db.delete(item); db.commit()
    return {"deleted": True, "id": availability_id}

@walker.get("/me/bookings")
def my_walker_bookings(user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not profile: raise HTTPException(404, "ابتدا پروفایل را تکمیل کنید")
    bookings = list(db.scalars(select(DogWalkerBooking).where(DogWalkerBooking.dog_walker_profile_id == profile.id).order_by(DogWalkerBooking.start_at.desc())).all())
    result = []
    for booking in bookings:
        customer_profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == booking.customer_id))
        customer = db.get(User, booking.customer_id)
        address = db.get(CustomerAddress, booking.address_id)
        pets = list(db.scalars(select(Pet).where(Pet.id.in_(booking.pet_ids or []))).all()) if booking.pet_ids else []
        result.append({
            "id": booking.id,
            "dog_walker_profile_id": booking.dog_walker_profile_id,
            "customer_id": booking.customer_id,
            "address_id": booking.address_id,
            "booking_date": booking.booking_date,
            "start_at": booking.start_at,
            "end_at": booking.end_at,
            "status": booking.status,
            "pet_ids": booking.pet_ids,
            "pet_names": [pet.name for pet in pets],
            "customer_note": booking.customer_note,
            "total_amount": booking.total_amount,
            "customer_full_name": customer_profile.full_name if customer_profile else (customer.email if customer else "—"),
            "customer_phone": customer_profile.phone_number if customer_profile else None,
            "address_label": address.label if address else None,
            "address": address.address if address else None,
            "postal_code": address.postal_code if address else None,
        })
    return result

@walker.post("/me/bookings/{booking_id}/{decision}")
def decide_walker_booking(booking_id: int, decision: str, user: User = Depends(require_roles(UserRole.dog_walker)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.user_id == user.id))
    if not profile: raise HTTPException(404, "ابتدا پروفایل را تکمیل کنید")
    if decision not in {"confirm", "reject"}: raise HTTPException(400, "تصمیم نامعتبر است")
    booking = db.scalar(select(DogWalkerBooking).where(
        DogWalkerBooking.id == booking_id,
        DogWalkerBooking.dog_walker_profile_id == profile.id,
    ))
    if not booking: raise HTTPException(404, "رزرو پیدا نشد")
    if booking.status != "pending": raise HTTPException(409, "این درخواست قبلاً بررسی شده است")
    start_at = booking.start_at if booking.start_at.tzinfo else booking.start_at.replace(tzinfo=timezone.utc)
    if start_at <= datetime.now(timezone.utc): raise HTTPException(409, "زمان این درخواست گذشته است")
    booking.status = "confirmed" if decision == "confirm" else "rejected"
    db.commit(); db.refresh(booking)
    return booking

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
    for selected_time in requested_times:
        start = _walker_slot_start_utc(payload.booking_date, selected_time); end = start + timedelta(hours=1)
        slot_end_time = (datetime.combine(payload.booking_date, selected_time) + timedelta(hours=1)).time()
        available = db.scalar(select(DogWalkerAvailability).where(
            DogWalkerAvailability.dog_walker_profile_id == profile.id,
            DogWalkerAvailability.availability_date == payload.booking_date,
            DogWalkerAvailability.start_time == selected_time,
            DogWalkerAvailability.end_time == slot_end_time,
            DogWalkerAvailability.is_active.is_(True),
        ).with_for_update())
        if not available: raise HTTPException(409, f"سانس {selected_time.strftime('%H:%M')} در برنامه dog walker آزاد نیست")
        existing = db.scalars(select(DogWalkerBooking).where(DogWalkerBooking.dog_walker_profile_id == profile.id, DogWalkerBooking.booking_date == payload.booking_date, DogWalkerBooking.start_at == start, DogWalkerBooking.status.in_(["pending", "confirmed"]))).all()
        booked_pets = sum(len(item.pet_ids or []) for item in existing)
        if booked_pets + len(set(payload.pet_ids)) > available.capacity:
            raise HTTPException(409, f"ظرفیت سانس {selected_time.strftime('%H:%M')} تکمیل شده است")
        created.append(DogWalkerBooking(dog_walker_profile_id=profile.id, customer_id=user.id, address_id=address.id, booking_date=payload.booking_date, start_at=start, end_at=end, pet_ids=list(dict.fromkeys(payload.pet_ids)), customer_note=payload.customer_note, total_amount=Decimal("400000")))
    db.add_all(created); db.commit()
    for item in created: db.refresh(item)
    return created

@customer.get("/me/dog-walker-bookings")
def my_dog_walker_bookings(user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    rows = db.execute(
        select(DogWalkerBooking, DogWalkerProfile.full_name)
        .join(DogWalkerProfile, DogWalkerProfile.id == DogWalkerBooking.dog_walker_profile_id)
        .where(DogWalkerBooking.customer_id == user.id)
        .order_by(DogWalkerBooking.start_at.desc())
    ).all()
    return [{
        "id": booking.id,
        "dog_walker_profile_id": booking.dog_walker_profile_id,
        "customer_id": booking.customer_id,
        "address_id": booking.address_id,
        "booking_date": booking.booking_date,
        "start_at": booking.start_at,
        "end_at": booking.end_at,
        "status": booking.status,
        "pet_ids": booking.pet_ids,
        "customer_note": booking.customer_note,
        "total_amount": booking.total_amount,
        "walker_name": walker_name,
    } for booking, walker_name in rows]

@customer.post("/me/dog-walker-bookings/{booking_id}/cancel")
def cancel_my_dog_walker_booking(booking_id: int, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    booking = db.scalar(select(DogWalkerBooking).where(
        DogWalkerBooking.id == booking_id,
        DogWalkerBooking.customer_id == user.id,
    ))
    if not booking: raise HTTPException(404, "درخواست پیاده‌روی پیدا نشد")
    if booking.status not in {"pending", "confirmed"}:
        raise HTTPException(409, "این درخواست دیگر قابل لغو نیست")
    start_at = booking.start_at if booking.start_at.tzinfo else booking.start_at.replace(tzinfo=timezone.utc)
    if start_at <= datetime.now(timezone.utc):
        raise HTTPException(409, "پس از شروع زمان پیاده‌روی امکان لغو وجود ندارد")
    booking.status = "cancelled_by_customer"
    db.commit(); db.refresh(booking)
    return booking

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
