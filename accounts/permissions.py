from django.db.models import Q
from django.utils import timezone

from .models import AccessGrant, User


VALID_PATIENT_PERMISSIONS = {
    "view_profile",
    "view_medical_history",
    "view_medications",
    "view_reports",
    "view_lab_results",
    "view_health_trends",
    "view_emergency_info",
}


def has_patient_access(user, patient, permission):
    """Check whether a user has the requested permission for a patient."""

    if not user.is_authenticated:
        return False

    # Only patient accounts can be the owner of patient records.
    if patient.role != User.Role.PATIENT:
        return False

    # Patients can access their own information.
    if user == patient and user.role == User.Role.PATIENT:
        return True

    # Reject unknown permission names.
    if permission not in VALID_PATIENT_PERMISSIONS:
        return False

    # Only caregivers and healthcare professionals can receive access.
    if user.role not in {
        User.Role.CAREGIVER,
        User.Role.HEALTHCARE_PROFESSIONAL,
    }:
        return False

    now = timezone.now()

    return AccessGrant.objects.filter(
        patient=patient,
        grantee=user,
        status=AccessGrant.Status.ACTIVE,
        **{permission: True},
    ).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    ).exists()