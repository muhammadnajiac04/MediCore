from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import (
    AccessGrantForm,
    CaregiverProfileForm,
    HealthcareProfessionalProfileForm,
    PatientProfileForm,
    UserRegistrationForm,
)
from .models import (
    AccessGrant,
    CaregiverProfile,
    HealthcareProfessionalProfile,
    PatientProfile,
    User,
)
from .permissions import has_patient_access


def register(request):


    if request.method == "POST":
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data["password"])
            user.save()

            if user.role == User.Role.PATIENT:
                PatientProfile.objects.get_or_create(user=user)
                destination = "profile_edit"
            elif user.role == User.Role.CAREGIVER:
                CaregiverProfile.objects.get_or_create(user=user)
                destination = "caregiver_dashboard"
            elif user.role == User.Role.HEALTHCARE_PROFESSIONAL:
                HealthcareProfessionalProfile.objects.get_or_create(
                    user=user,
                    defaults={"profession": HealthcareProfessionalProfile.Profession.DOCTOR},
                )
                destination = "professional_dashboard"
            else:
                destination = "patient_dashboard"

            login(request, user)
            messages.success(
                request,
                f"Welcome to HealthBridge, {user.first_name or user.username}! Your account was created successfully.",
            )
            return redirect(destination)
    else:
        form = UserRegistrationForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form},
    )


@login_required
def profile_detail(request, user_id=None):
    """
    View patient profile or own caregiver/doctor profile.
    If user_id is provided, checks permissions via AccessGrant.
    Otherwise displays the logged-in user's profile.
    """
    if user_id and user_id != request.user.id:
        target_patient = get_object_or_404(User, id=user_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_profile"):
            messages.error(request, "You do not have permission to view this patient profile.")
            if request.user.role == User.Role.CAREGIVER:
                return redirect("caregiver_dashboard")
            elif request.user.role == User.Role.HEALTHCARE_PROFESSIONAL:
                return redirect("professional_dashboard")
            return redirect("patient_dashboard")
        profile_user = target_patient
        profile = getattr(profile_user, "patient_profile", None)
    else:
        profile_user = request.user
        if profile_user.role == User.Role.PATIENT:
            profile = getattr(profile_user, "patient_profile", None)
        elif profile_user.role == User.Role.CAREGIVER:
            profile, _ = CaregiverProfile.objects.get_or_create(user=profile_user)
        elif profile_user.role == User.Role.HEALTHCARE_PROFESSIONAL:
            profile, _ = HealthcareProfessionalProfile.objects.get_or_create(
                user=profile_user,
                defaults={"profession": HealthcareProfessionalProfile.Profession.DOCTOR},
            )
        else:
            profile = None

    return render(
        request,
        "accounts/profile_detail.html",
        {
            "profile_user": profile_user,
            "profile": profile,
            "is_own_profile": (profile_user == request.user),
        },
    )


@login_required
def profile_edit(request):
    """
    Create or edit the authenticated user's profile based on their role.
    """
    user = request.user

    if user.role == User.Role.PATIENT:
        profile, _ = PatientProfile.objects.get_or_create(user=user)
        form_class = PatientProfileForm
    elif user.role == User.Role.CAREGIVER:
        profile, _ = CaregiverProfile.objects.get_or_create(user=user)
        form_class = CaregiverProfileForm
    elif user.role == User.Role.HEALTHCARE_PROFESSIONAL:
        profile, _ = HealthcareProfessionalProfile.objects.get_or_create(
            user=user,
            defaults={"profession": HealthcareProfessionalProfile.Profession.DOCTOR},
        )
        form_class = HealthcareProfessionalProfileForm
    else:
        messages.error(request, "Unknown role for profile management.")
        return redirect("patient_dashboard")

    if request.method == "POST":
        form = form_class(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been successfully updated.")
            return redirect("profile_detail")
    else:
        form = form_class(instance=profile)

    return render(
        request,
        "accounts/profile_form.html",
        {
            "form": form,
            "profile": profile,
            "role": user.role,
        },
    )


@login_required
def access_grant_list(request):
    """
    Display access grants created by the authenticated patient.
    """
    if request.user.role != User.Role.PATIENT:
        messages.error(request, "Only patient accounts can manage access grants.")
        return redirect("patient_dashboard")

    grants = (
        AccessGrant.objects
        .filter(patient=request.user)
        .select_related("grantee")
        .order_by("-granted_at")
    )

    return render(
        request,
        "accounts/access_grant_list.html",
        {
            "grants": grants,
        },
    )


@login_required
def access_grant_create(request):
    """
    Grant selected health-information permissions to a caregiver
    or healthcare professional.
    """
    if request.user.role != User.Role.PATIENT:
        messages.error(request, "Only patient accounts can grant access.")
        return redirect("patient_dashboard")

    if request.method == "POST":
        form = AccessGrantForm(request.POST)

        if form.is_valid():
            grant = form.save(commit=False)
            grant.patient = request.user
            grant.status = AccessGrant.Status.ACTIVE
            grant.save()

            messages.success(
                request,
                "Health information access has been granted successfully.",
            )
            return redirect("access_grant_list")
    else:
        form = AccessGrantForm()

    return render(
        request,
        "accounts/access_grant_form.html",
        {
            "form": form,
        },
    )


@login_required
@require_POST
def access_grant_revoke(request, grant_id):
    """
    Revoke an access grant owned by the authenticated patient.
    """
    if request.user.role != User.Role.PATIENT:
        messages.error(request, "Only patient accounts can revoke access.")
        return redirect("patient_dashboard")

    grant = get_object_or_404(
        AccessGrant,
        id=grant_id,
        patient=request.user,
    )

    grant.status = AccessGrant.Status.REVOKED
    grant.revoked_at = timezone.now()
    grant.save(update_fields=["status", "revoked_at"])

    messages.success(request, "Access has been revoked successfully.")
    return redirect("access_grant_list")