from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import PatientProfileForm
from .models import PatientProfile, User
from .permissions import has_patient_access


@login_required
def profile_detail(request, user_id=None):
    """
    View patient profile.
    If user_id is provided, checks permissions via AccessGrant.
    Otherwise displays the logged-in user's profile.
    """
    if user_id and user_id != request.user.id:
        target_patient = get_object_or_404(User, id=user_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_profile"):
            messages.error(request, "You do not have permission to view this patient profile.")
            return redirect("patient_dashboard")
        profile_user = target_patient
    else:
        profile_user = request.user

    profile = getattr(profile_user, "patient_profile", None)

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
    Create or edit the authenticated patient's profile.
    Only patients can modify their own profile.
    """
    if request.user.role != User.Role.PATIENT:
        messages.error(request, "Only patient accounts maintain a personal health profile.")
        return redirect("patient_dashboard")

    profile, _ = PatientProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":
        form = PatientProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Your health profile has been successfully updated.")
            return redirect("profile_detail")
    else:
        form = PatientProfileForm(instance=profile)

    return render(
        request,
        "accounts/profile_form.html",
        {
            "form": form,
            "profile": profile,
        },
    )
