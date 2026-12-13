import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.auth import router as auth_router
from app.api.v1.admin_veterinarians import router as admin_veterinarian_router
from app.api.v1.appointments import customer_router as appointment_customer_router
from app.api.v1.appointments import public_router as appointment_public_router
from app.api.v1.appointments import vet_router as appointment_vet_router
from app.api.v1.customers import router as customer_router
from app.api.v1.chat import router as chat_router
from app.api.v1.health import router as health_router
from app.api.v1.pets import router as pets_router
from app.api.v1.triage import router as triage_router
from app.api.v1.public_veterinarians import router as public_veterinarian_router
from app.api.v1.veterinarians import router as veterinarian_router
from app.api.v1.marketplace import shop as shop_router, walker as walker_router, customer as marketplace_customer_router, admin as marketplace_admin_router
from app.api.v1.admin_users import router as admin_users_router
from app.api.v1.admin_reports import router as admin_reports_router
from app.api.v1.emergency import router as emergency_router
from app.core.config import get_settings

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")

app = FastAPI(title="Petora API", version="0.1.0", docs_url="/docs")
Path(settings.upload_dir, "pets").mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=settings.upload_dir), name="media")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)
app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(admin_veterinarian_router, prefix="/api/v1")
app.include_router(appointment_customer_router, prefix="/api/v1")
app.include_router(appointment_public_router, prefix="/api/v1")
app.include_router(customer_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(pets_router, prefix="/api/v1")
app.include_router(triage_router, prefix="/api/v1")
app.include_router(public_veterinarian_router, prefix="/api/v1")
app.include_router(veterinarian_router, prefix="/api/v1")
app.include_router(appointment_vet_router, prefix="/api/v1")
app.include_router(shop_router, prefix="/api/v1")
app.include_router(walker_router, prefix="/api/v1")
app.include_router(marketplace_customer_router, prefix="/api/v1")
app.include_router(marketplace_admin_router, prefix="/api/v1")
app.include_router(admin_users_router, prefix="/api/v1")
app.include_router(admin_reports_router, prefix="/api/v1")
app.include_router(emergency_router, prefix="/api/v1")
