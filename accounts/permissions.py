from django.utils import timezone

from .models import User, AccessGrant


def has_patient_access(user, patient, permission):
    """
    Check whether a user is allowed to access a patient's information.

    The patient always has access to their own information.
    Other users need an active, non-expired AccessGrant.
    """

    # Patient owns their own health information.
    if user == patient:
        return True

    # Only caregivers and healthcare professionals can receive access.
    if user.role not in {
        User.Role.CAREGIVER,
        User.Role.HEALTHCARE_PROFESSIONAL,
    }:
        return False

    grant = AccessGrant.objects.filter(
        patient=patient,
        grantee=user,
        status=AccessGrant.Status.ACTIVE,
    ).first()

    if grant is None:
        return False

    # Check expiration.
    if grant.expires_at is not None:
        if grant.expires_at <= timezone.now():
            return False

    # Check requested permission.
    return getattr(grant, permission, False)