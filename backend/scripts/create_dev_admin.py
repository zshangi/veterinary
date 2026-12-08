"""Interactively provision an administrator in a development database only."""

from getpass import getpass

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import AccountStatus, User, UserRole


def main() -> int:
    settings = get_settings()
    if settings.app_env != "development":
        print("Refusing to create an admin: APP_ENV must be exactly 'development'.")
        return 1

    email = input("Admin email: ").strip().casefold()
    if not email or "@" not in email or email.startswith("@") or email.endswith("@"):
        print("Invalid email address.")
        return 1

    password = getpass("Admin password (input hidden): ")
    if len(password) < 8 or len(password) > 128:
        print("Password must be between 8 and 128 characters.")
        return 1

    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing:
            print(
                f"Account already exists for {email}; no role, password, or status changes were made "
                f"(role={existing.role.value}, status={existing.account_status.value})."
            )
            return 0

        user = User(
            email=email,
            password_hash=hash_password(password),
            role=UserRole.admin,
            account_status=AccountStatus.active,
        )
        db.add(user)
        db.commit()

    print(f"Created active development admin account for {email}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
