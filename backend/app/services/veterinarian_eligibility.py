from sqlalchemy import and_

from app.models import User, AccountStatus, VeterinarianProfile, VeterinarianVerificationStatus


def is_veterinarian_eligible(profile: VeterinarianProfile, user: User) -> bool:
    return (
        profile.verification_status is VeterinarianVerificationStatus.approved
        and profile.is_public
        and user.account_status is AccountStatus.active
    )


def eligible_veterinarian_clause():
    return and_(
        VeterinarianProfile.verification_status == VeterinarianVerificationStatus.approved,
        VeterinarianProfile.is_public.is_(True),
        User.account_status == AccountStatus.active,
    )
