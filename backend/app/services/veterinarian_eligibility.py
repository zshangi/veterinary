from sqlalchemy import and_, exists, or_, select

from app.models import User, AccountStatus, VeterinarianProfile, VeterinarianServiceRequest, VeterinarianServiceStatus, VeterinarianServiceType, VeterinarianVerificationStatus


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


def eligible_service_clause(service_type: VeterinarianServiceType):
    request = exists(select(VeterinarianServiceRequest.id).where(VeterinarianServiceRequest.veterinarian_profile_id == VeterinarianProfile.id, VeterinarianServiceRequest.service_type == service_type, VeterinarianServiceRequest.status == VeterinarianServiceStatus.approved))
    # Existing installations predate service requests; retain their online-visit visibility.
    legacy_online = service_type is VeterinarianServiceType.online_visit and ~exists(select(VeterinarianServiceRequest.id).where(VeterinarianServiceRequest.veterinarian_profile_id == VeterinarianProfile.id))
    return and_(eligible_veterinarian_clause(), or_(request, legacy_online))
