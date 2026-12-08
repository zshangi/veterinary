from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.api.v1.auth import require_roles
from app.db.session import get_db
from app.models import AccountStatus, CustomerAddress, DogWalkerAvailability, DogWalkerBooking, DogWalkerProfile, MarketplaceVerificationStatus, Product, ProductCategory, User, UserRole

shop = APIRouter(prefix="/shop", tags=["shop"])
walker = APIRouter(prefix="/dog-walkers", tags=["dog walkers"])
customer = APIRouter(prefix="/customers", tags=["customer addresses"])
admin = APIRouter(prefix="/admin/marketplace", tags=["marketplace administration"])

class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    parent_id: int | None = None
class ProductIn(BaseModel):
    category_id: int
    name: str = Field(min_length=1, max_length=180)
    price: Decimal = Field(gt=0)
    description: str | None = Field(default=None, max_length=4000)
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
class BookingIn(BaseModel):
    walker_id: int
    address_id: int
    booking_date: date
    start_time: time

def _category(c: ProductCategory) -> dict:
    return {"id": c.id, "name": c.name, "parent_id": c.parent_id}
def _product(p: Product, c: ProductCategory) -> dict:
    return {"id": p.id, "name": p.name, "price": p.price, "description": p.description, "category_id": c.id, "category_name": c.name, "is_active": p.is_active}

@shop.get("")
def public_shop(db: Session = Depends(get_db)):
    rows = db.execute(select(Product, ProductCategory).join(ProductCategory, Product.category_id == ProductCategory.id).where(Product.is_active.is_(True)).order_by(Product.created_at.desc())).all()
    return {"categories": [_category(c) for c in db.scalars(select(ProductCategory).order_by(ProductCategory.name)).all()], "products": [_product(p, c) for p, c in rows]}

@shop.post("/categories")
def create_category(payload: CategoryIn, user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    if user.role == UserRole.pet_shop_manager and user.account_status != AccountStatus.active: raise HTTPException(403, "حساب فروشگاه هنوز توسط ادمین تأیید نشده است")
    if payload.parent_id and not db.get(ProductCategory, payload.parent_id): raise HTTPException(404, "طبقه اصلی پیدا نشد")
    item = ProductCategory(**payload.model_dump()); db.add(item); db.commit(); db.refresh(item); return _category(item)

@shop.post("/products")
def create_product(payload: ProductIn, user: User = Depends(require_roles(UserRole.admin, UserRole.pet_shop_manager)), db: Session = Depends(get_db)):
    if user.role == UserRole.pet_shop_manager and user.account_status != AccountStatus.active: raise HTTPException(403, "حساب فروشگاه هنوز توسط ادمین تأیید نشده است")
    category = db.get(ProductCategory, payload.category_id)
    if not category: raise HTTPException(404, "طبقه محصول پیدا نشد")
    item = Product(**payload.model_dump(), created_by_user_id=user.id); db.add(item); db.commit(); db.refresh(item); return _product(item, category)

@customer.get("/me/addresses")
def list_addresses(user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    return db.scalars(select(CustomerAddress).where(CustomerAddress.customer_id == user.id).order_by(CustomerAddress.created_at.desc())).all()

@customer.post("/me/addresses")
def add_address(payload: AddressIn, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    item = CustomerAddress(customer_id=user.id, **payload.model_dump()); db.add(item); db.commit(); db.refresh(item); return item

@walker.get("")
def list_walkers(db: Session = Depends(get_db)):
    profiles = db.scalars(select(DogWalkerProfile).where(DogWalkerProfile.is_public.is_(True), DogWalkerProfile.verification_status == MarketplaceVerificationStatus.approved)).all()
    return [{**{k: getattr(p, k) for k in ("id", "full_name", "phone_number", "biography", "service_area")}, "customer_count": db.scalar(select(func.count(func.distinct(DogWalkerBooking.customer_id))).where(DogWalkerBooking.dog_walker_profile_id == p.id, DogWalkerBooking.status.in_(["pending", "confirmed"]))) or 0} for p in profiles]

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
    for item in items:
        if item.end_time - item.start_time != timedelta(hours=2): raise HTTPException(422, "هر زمان dog walker باید دقیقاً دو ساعت باشد")
        db.add(DogWalkerAvailability(dog_walker_profile_id=profile.id, start_time=item.start_time, end_time=item.end_time, weekday=item.weekday))
    db.commit(); return my_availability(user, db)

@walker.post("/bookings")
def book_walker(payload: BookingIn, user: User = Depends(require_roles(UserRole.customer)), db: Session = Depends(get_db)):
    profile = db.scalar(select(DogWalkerProfile).where(DogWalkerProfile.id == payload.walker_id, DogWalkerProfile.is_public.is_(True), DogWalkerProfile.verification_status == MarketplaceVerificationStatus.approved))
    address = db.scalar(select(CustomerAddress).where(CustomerAddress.id == payload.address_id, CustomerAddress.customer_id == user.id))
    if not profile or not address: raise HTTPException(404, "dog walker یا آدرس پیدا نشد")
    start = datetime.combine(payload.booking_date, payload.start_time, tzinfo=timezone.utc); end = start + timedelta(hours=2)
    slot_end_time = (datetime.combine(payload.booking_date, payload.start_time) + timedelta(hours=2)).time()
    persian_weekday = (payload.booking_date.weekday() + 2) % 7
    available = db.scalar(select(DogWalkerAvailability).where(DogWalkerAvailability.dog_walker_profile_id == profile.id, DogWalkerAvailability.weekday == persian_weekday, DogWalkerAvailability.start_time <= payload.start_time, DogWalkerAvailability.end_time >= slot_end_time))
    if not available: raise HTTPException(409, "این زمان در برنامه dog walker آزاد نیست")
    conflict = db.scalar(select(DogWalkerBooking).where(DogWalkerBooking.dog_walker_profile_id == profile.id, DogWalkerBooking.status.in_(["pending", "confirmed"]), DogWalkerBooking.start_at < end, DogWalkerBooking.end_at > start))
    if conflict: raise HTTPException(409, "این زمان قبلاً رزرو شده است")
    item = DogWalkerBooking(dog_walker_profile_id=profile.id, customer_id=user.id, address_id=address.id, booking_date=payload.booking_date, start_at=start, end_at=end)
    db.add(item); db.commit(); db.refresh(item); return item

@admin.get("/dog-walkers")
def admin_walkers(_: User = Depends(require_roles(UserRole.admin)), db: Session = Depends(get_db)):
    return db.scalars(select(DogWalkerProfile).order_by(DogWalkerProfile.created_at.desc())).all()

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
