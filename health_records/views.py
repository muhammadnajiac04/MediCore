import json
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.utils import timezone
from accounts.models import AccessGrant
from accounts.models import User
from accounts.permissions import has_patient_access
from .forms import (
    LaboratoryResultForm,
    MedicalHistoryForm,
    MedicalReportForm,
    MedicationForm,
)
from .models import (
    AIConversation,
    HealthAnalysis,
    HealthRecommendation,
    LaboratoryResult,
    MedicalHistory,
    MedicalReport,
    Medication,
)
from .services.ai_service import ask_ai_assistant, generate_report_analysis
from .services.dashboard_service import get_patient_dashboard_data
from .services.ocr import process_medical_report
from .services.trend_service import (
    calculate_trend_statistics,
    get_available_laboratory_tests,
    get_laboratory_trend,
)




def _require_patient_or_redirect(request):
    """Prevent non-patient accounts from opening their own patient lists."""
    if request.user.role == User.Role.PATIENT:
        return None

    if request.user.role == User.Role.CAREGIVER:
        destination = "caregiver_dashboard"
    elif request.user.role == User.Role.HEALTHCARE_PROFESSIONAL:
        destination = "professional_dashboard"
    else:
        destination = "login"

    messages.error(
        request,
        "Select a patient from your dashboard to view authorized records.",
    )
    return redirect(destination)


def _role_dashboard_redirect(request, error_message=None):
    """Redirect a user to their role-appropriate dashboard with an optional message."""
    if error_message:
        messages.error(request, error_message)
    if request.user.role == User.Role.CAREGIVER:
        return redirect("caregiver_dashboard")
    elif request.user.role == User.Role.HEALTHCARE_PROFESSIONAL:
        return redirect("professional_dashboard")
    return redirect("patient_dashboard")




@login_required
def patient_dashboard(request):
    user = request.user

    if user.role == User.Role.CAREGIVER:
        return redirect("caregiver_dashboard")

    if user.role == User.Role.HEALTHCARE_PROFESSIONAL:
        return redirect("professional_dashboard")

    if user.role != User.Role.PATIENT:
        messages.error(request, "Your account role is not recognized.")
        return redirect("login")

    dashboard_data = get_patient_dashboard_data(user)

    return render(
        request,
        "health_records/dashboard.html",
        {"dashboard": dashboard_data},
    )
# ============================================================
# MEDICAL HISTORY CRUD
# ============================================================
def _get_accessible_patient_grants(user):
    """Return active, non-expired access grants for this user."""
    return (
        AccessGrant.objects
        .filter(
            grantee=user,
            status=AccessGrant.Status.ACTIVE,
        )
        .filter(
            Q(expires_at__isnull=True)
            | Q(expires_at__gt=timezone.now())
        )
        .select_related("patient")
        .order_by("-granted_at")
    )


@login_required
def caregiver_dashboard(request):
    if request.user.role != User.Role.CAREGIVER:
        messages.error(request, "This dashboard is for caregivers only.")
        return redirect("patient_dashboard")

    grants = _get_accessible_patient_grants(request.user)

    return render(
        request,
        "health_records/caregiver_dashboard.html",
        {"patient_grants": grants},
    )


@login_required
def professional_dashboard(request):
    if request.user.role != User.Role.HEALTHCARE_PROFESSIONAL:
        messages.error(
            request,
            "This dashboard is for healthcare professionals only.",
        )
        return redirect("patient_dashboard")

    grants = _get_accessible_patient_grants(request.user)

    return render(
        request,
        "health_records/professional_dashboard.html",
        {"patient_grants": grants},
    ) 
    
@login_required
def medical_history_list(request, patient_id=None):
    if request.user.role != User.Role.PATIENT:
        if patient_id is None or patient_id == request.user.id:
            return _require_patient_or_redirect(request)
    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_medical_history"):
            return _role_dashboard_redirect(request, "Access denied to patient's medical history.")
        patient = target_patient
        is_owner = False
    else:
        patient = request.user
        is_owner = True

    history_items = MedicalHistory.objects.filter(patient=patient).order_by(
        "-event_date", "-created_at"
    )

    query = request.GET.get("q", "").strip()
    history_type = request.GET.get("type", "").strip()

    if query:
        history_items = history_items.filter(
            Q(title__icontains=query) | Q(description__icontains=query)
        )
    if history_type:
        history_items = history_items.filter(history_type=history_type)

    return render(
        request,
        "health_records/history_list.html",
        {
            "history_items": history_items,
            "patient": patient,
            "is_owner": is_owner,
            "query": query,
            "history_type": history_type,
            "type_choices": MedicalHistory.HistoryType.choices,
        },
    )


@login_required
def medical_history_create(request):
    if request.user.role != User.Role.PATIENT:
        messages.error(request, "Only patient accounts can create medical history records.")
        return redirect("patient_dashboard")

    if request.method == "POST":
        form = MedicalHistoryForm(request.POST)
        if form.is_valid():
            history = form.save(commit=False)
            history.patient = request.user
            history.save()
            messages.success(request, f"Medical history record '{history.title}' added.")
            return redirect("medical_history_list")
    else:
        form = MedicalHistoryForm()

    return render(
        request,
        "health_records/history_form.html",
        {"form": form, "action": "Add"},
    )


@login_required
def medical_history_update(request, pk):
    history = get_object_or_404(MedicalHistory, id=pk, patient=request.user)

    if request.method == "POST":
        form = MedicalHistoryForm(request.POST, instance=history)
        if form.is_valid():
            form.save()
            messages.success(request, f"Medical history record '{history.title}' updated.")
            return redirect("medical_history_list")
    else:
        form = MedicalHistoryForm(instance=history)

    return render(
        request,
        "health_records/history_form.html",
        {"form": form, "history": history, "action": "Edit"},
    )


@login_required
@require_POST
def medical_history_delete(request, pk):
    history = get_object_or_404(MedicalHistory, id=pk, patient=request.user)
    title = history.title
    history.delete()
    messages.success(request, f"Medical history record '{title}' has been removed.")
    return redirect("medical_history_list")


# ============================================================
# MEDICATION CRUD
# ============================================================



@login_required
def medication_list(request, patient_id=None):
    if request.user.role != User.Role.PATIENT:
        if patient_id is None or patient_id == request.user.id:
            return _require_patient_or_redirect(request)

    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(
            User,
            id=patient_id,
            role=User.Role.PATIENT,
        )

        if not has_patient_access(
            request.user,
            target_patient,
            "view_medications",
        ):
            return _role_dashboard_redirect(
                request,
                "Access denied to patient's medications.",
            )

        patient = target_patient
        is_owner = False
    else:
        patient = request.user
        is_owner = True

    active_medications = Medication.objects.filter(
        patient=patient,
        is_active=True,
    ).order_by("-created_at")

    inactive_medications = Medication.objects.filter(
        patient=patient,
        is_active=False,
    ).order_by("-end_date", "-updated_at")

    return render(
        request,
        "health_records/medication_list.html",
        {
            "active_medications": active_medications,
            "inactive_medications": inactive_medications,
            "patient": patient,
            "is_owner": is_owner,
        },
    )



@login_required
def medication_create(request):
    if request.user.role != User.Role.PATIENT:
        messages.error(request, "Only patient accounts can record medications.")
        return redirect("patient_dashboard")

    if request.method == "POST":
        form = MedicationForm(request.POST)
        if form.is_valid():
            medication = form.save(commit=False)
            medication.patient = request.user
            medication.save()
            messages.success(request, f"Medication '{medication.name}' has been added.")
            return redirect("medication_list")
    else:
        form = MedicationForm(initial={"is_active": True})

    return render(
        request,
        "health_records/medication_form.html",
        {"form": form, "action": "Add"},
    )


@login_required
def medication_update(request, pk):
    medication = get_object_or_404(Medication, id=pk, patient=request.user)

    if request.method == "POST":
        form = MedicationForm(request.POST, instance=medication)
        if form.is_valid():
            form.save()
            messages.success(request, f"Medication '{medication.name}' updated.")
            return redirect("medication_list")
    else:
        form = MedicationForm(instance=medication)

    return render(
        request, 
        "health_records/medication_form.html",
        {"form": form, "medication": medication, "action": "Edit"},
    )


@login_required
@require_POST
def medication_toggle_status(request, pk):
    medication = get_object_or_404(Medication, id=pk, patient=request.user)
    medication.is_active = not medication.is_active
    medication.save(update_fields=["is_active", "updated_at"])
    status_label = "active" if medication.is_active else "inactive"
    messages.info(request, f"'{medication.name}' marked as {status_label}.")
    return redirect("medication_list")


@login_required
@require_POST
def medication_delete(request, pk):
    medication = get_object_or_404(Medication, id=pk, patient=request.user)
    name = medication.name
    medication.delete()
    messages.success(request, f"Medication '{name}' removed from records.")
    return redirect("medication_list")


# ============================================================
# MEDICAL REPORTS & OCR
# ============================================================


@login_required
def medical_report_list(request, patient_id=None):
    if request.user.role != User.Role.PATIENT:
        if patient_id is None or patient_id == request.user.id:
            return _require_patient_or_redirect(request)
    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_reports"):
            return _role_dashboard_redirect(request, "Access denied to patient's reports.")
        patient = target_patient
        is_owner = False
    else:
        patient = request.user
        is_owner = True

    reports = MedicalReport.objects.filter(patient=patient).order_by(
        "-report_date", "-created_at"
    )

    query = request.GET.get("q", "").strip()
    report_type = request.GET.get("type", "").strip()
    status = request.GET.get("status", "").strip()

    if query:
        reports = reports.filter(title__icontains=query)
    if report_type:
        reports = reports.filter(report_type=report_type)
    if status:
        reports = reports.filter(ocr_status=status)

    return render(
        request,
        "health_records/report_list.html",
        {
            "reports": reports,
            "patient": patient,
            "is_owner": is_owner,
            "query": query,
            "report_type": report_type,
            "status": status,
            "type_choices": MedicalReport.ReportType.choices,
            "status_choices": MedicalReport.OCRStatus.choices,
        },
    )


@login_required
def upload_medical_report(request):
    if request.user.role != User.Role.PATIENT:
        messages.error(request, "Only patient accounts can upload medical reports.")
        return redirect("patient_dashboard")

    if request.method == "POST":
        form = MedicalReportForm(request.POST, request.FILES)
        if form.is_valid():
            report = form.save(commit=False)
            report.patient = request.user
            report.save()

            process_medical_report(report)

            # Automatically synthesize AI health analysis for the uploaded report
            try:
                generate_report_analysis(report)
            except Exception:
                pass

            if report.ocr_status == MedicalReport.OCRStatus.COMPLETED:
                messages.success(request, "Report uploaded, parsed by OCR, and AI health analysis synthesized.")
            else:
                messages.warning(
                    request,
                    "Report uploaded. OCR parsing could not extract laboratory values automatically. You can review the file."
                )

            return redirect("medical_report_detail", report_id=report.id)
    else:
        form = MedicalReportForm()

    return render(
        request,
        "health_records/upload_report.html",
        {"form": form},
    )


@login_required
def medical_report_detail(request, report_id):
    report = get_object_or_404(MedicalReport, id=report_id)

    # Ownership OR verified AccessGrant
    if report.patient != request.user:
        if not has_patient_access(request.user, report.patient, "view_reports"):
            return _role_dashboard_redirect(request, "You do not have authorization to view this medical report.")

    laboratory_results = report.laboratory_results.all()
    analysis = getattr(report, "analysis", None)
    recommendations = analysis.recommendations.all().order_by("priority") if analysis else []

    return render(
        request,
        "health_records/report_detail.html",
        {
            "report": report,
            "laboratory_results": laboratory_results,
            "analysis": analysis,
            "recommendations": recommendations,
            "is_owner": (report.patient == request.user),
        },
    )


@login_required
@require_POST
def medical_report_delete(request, report_id):
    report = get_object_or_404(MedicalReport, id=report_id, patient=request.user)
    title = report.title
    report.delete()
    messages.success(request, f"Report '{title}' and extracted lab values deleted.")
    return redirect("medical_report_list")


# ============================================================
# LABORATORY RESULTS & TRENDS
# ============================================================

@login_required
def laboratory_result_list(request, patient_id=None):
    if request.user.role != User.Role.PATIENT:
        if patient_id is None or patient_id == request.user.id:
            return _require_patient_or_redirect(request)

    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_lab_results"):
            return _role_dashboard_redirect(request, "Access denied to patient's laboratory results.")
        patient = target_patient
        is_owner = False
    else:
        patient = request.user
        is_owner = True

    results = LaboratoryResult.objects.filter(
        source_report__patient=patient
    ).select_related("source_report").order_by("-result_date", "-created_at")

    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()

    if query:
        results = results.filter(test_name__icontains=query)
    if status:
        results = results.filter(status=status)

    paginator = Paginator(results, 25)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        "health_records/laboratory_result_list.html",
        {
            "page_obj": page_obj,
            "patient": patient,
            "is_owner": is_owner,
            "query": query,
            "status": status,
            "status_choices": LaboratoryResult.ResultStatus.choices,
        },
    )


@login_required
def laboratory_result_create(request, report_id=None):
    """
    Allow a patient to manually enter a new laboratory result.
    """
    if request.user.role != User.Role.PATIENT:
        messages.error(request, "Only patient accounts can record laboratory results.")
        return redirect("patient_dashboard")

    report = None
    if report_id:
        report = get_object_or_404(MedicalReport, id=report_id, patient=request.user)

    if request.method == "POST":
        form = LaboratoryResultForm(request.POST)
        if form.is_valid():
            lab_result = form.save(commit=False)
            if report is None:
                report, _ = MedicalReport.objects.get_or_create(
                    patient=request.user,
                    title="Manual Laboratory Records",
                    defaults={
                        "report_type": MedicalReport.ReportType.BLOOD_TEST,
                        "ocr_status": MedicalReport.OCRStatus.COMPLETED,
                    },
                )
            lab_result.source_report = report
            lab_result.save()
            messages.success(request, f"Laboratory result '{lab_result.test_name}' recorded.")
            return redirect("laboratory_result_list")
    else:
        initial = {}
        if report and report.report_date:
            initial["result_date"] = report.report_date
        form = LaboratoryResultForm(initial=initial)

    return render(
        request,
        "health_records/laboratory_result_form.html",
        {"form": form, "report": report, "action": "Add"},
    )


@login_required
def laboratory_result_update(request, pk):
    """
    Allow a patient to manually correct an extracted or entered laboratory result.
    """
    lab_result = get_object_or_404(
        LaboratoryResult,
        id=pk,
        source_report__patient=request.user,
    )

    if request.method == "POST":
        form = LaboratoryResultForm(request.POST, instance=lab_result)
        if form.is_valid():
            form.save()
            messages.success(request, f"Laboratory result '{lab_result.test_name}' updated.")
            return redirect("laboratory_result_list")
    else:
        form = LaboratoryResultForm(instance=lab_result)

    return render(
        request,
        "health_records/laboratory_result_form.html",
        {"form": form, "lab_result": lab_result, "action": "Edit"},
    )


@login_required
@require_POST
def laboratory_result_delete(request, pk):
    """
    Allow a patient to delete an individual laboratory result.
    """
    lab_result = get_object_or_404(
        LaboratoryResult,
        id=pk,
        source_report__patient=request.user,
    )
    test_name = lab_result.test_name
    lab_result.delete()
    messages.success(request, f"Laboratory result '{test_name}' has been deleted.")
    return redirect("laboratory_result_list")


@login_required
def laboratory_trend(request, patient_id=None):
    if request.user.role != User.Role.PATIENT:
        if patient_id is None or patient_id == request.user.id:
            return _require_patient_or_redirect(request)

    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_health_trends"):
            return _role_dashboard_redirect(request, "Access denied to patient's health trends.")
        patient = target_patient
        is_owner = False
    else:
        patient = request.user
        is_owner = True

    test_name = request.GET.get("test", "").strip()
    available_tests = get_available_laboratory_tests(patient)
    trend_data = []
    trend_statistics = None

    if test_name:
        trend_data = get_laboratory_trend(patient, test_name)
        trend_statistics = calculate_trend_statistics(trend_data)

    return render(
        request,
        "health_records/laboratory_trend.html",
        {
            "patient": patient,
            "test_name": test_name,
            "trend_data": trend_data,
            "trend_statistics": trend_statistics,
            "available_tests": available_tests,
            "is_owner": is_owner,
        },
    )


@login_required
def emergency_summary(request, patient_id=None):
    """
    Display a concise, high-visibility summary of emergency health information:
    blood group, emergency contact with clickable dial link, documented allergies,
    and current active medications with dosages.
    """
    if request.user.role != User.Role.PATIENT:
        if patient_id is None or patient_id == request.user.id:
            return _require_patient_or_redirect(request)

    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_emergency_info"):
            return _role_dashboard_redirect(request, "Access denied to patient's emergency summary.")
        patient = target_patient
        is_owner = False
    else:
        patient = request.user
        is_owner = True

    patient_profile = getattr(patient, "patient_profile", None)
    active_medications = Medication.objects.filter(
        patient=patient,
        is_active=True,
    ).order_by("-created_at")

    allergies_history = MedicalHistory.objects.filter(
        patient=patient
    ).filter(
        Q(title__icontains="allerg") | Q(description__icontains="allerg")
    ).order_by("-event_date")

    return render(
        request,
        "health_records/emergency_summary.html",
        {
            "patient": patient,
            "patient_profile": patient_profile,
            "active_medications": active_medications,
            "allergies_history": allergies_history,
            "is_owner": is_owner,
        },
    )


# ============================================================
# AI HEALTH ANALYSIS & ASSISTANT
# ============================================================

@login_required
@require_POST
def generate_report_analysis_view(request, report_id):
    """
    Trigger or re-trigger AI health intelligence analysis for a specific medical report.
    Enforces ownership or active caregiver/doctor access.
    """
    report = get_object_or_404(MedicalReport, id=report_id)

    if report.patient != request.user:
        if not has_patient_access(request.user, report.patient, "view_reports"):
            return _role_dashboard_redirect(request, "Access denied to analyze this report.")

    analysis = generate_report_analysis(report)
    if analysis:
        messages.success(request, f"AI Health Analysis generated successfully via {analysis.ai_model}.")
    else:
        messages.warning(
            request,
            "Analysis could not be generated. Please ensure the report contains extracted lab values or OCR text."
        )

    return redirect("medical_report_detail", report_id=report.id)


@login_required
def ai_assistant_view(request):
    """
    Interactive AI Health Assistant for authenticated users.
    Accepts both JSON AJAX calls and traditional form submissions.
    Medical advice disclaimers are strictly enforced and emergencies intercepted.
    """
    if request.method == "POST":
        is_ajax = (
            request.headers.get("x-requested-with") == "XMLHttpRequest"
            or request.content_type == "application/json"
        )
        prompt = ""
        if request.content_type == "application/json":
            try:
                body = json.loads(request.body)
                prompt = body.get("prompt", "").strip()
            except Exception:
                prompt = ""
        else:
            prompt = request.POST.get("prompt", "").strip()

        if not prompt:
            if is_ajax:
                return JsonResponse({"status": "error", "message": "Please enter a question or prompt."}, status=400)
            messages.error(request, "Please enter a question or health query.")
            return redirect("ai_assistant")

        response_text = ask_ai_assistant(request.user, prompt)

        if is_ajax:
            latest_conv = AIConversation.objects.filter(patient=request.user).order_by("-created_at").first()
            ai_model_name = latest_conv.ai_model if latest_conv else "HealthBridge AI Assistant"
            return JsonResponse({
                "status": "success",
                "prompt": prompt,
                "response": response_text,
                "ai_model": ai_model_name,
            })
        return redirect("ai_assistant")

    conversations = AIConversation.objects.filter(
        patient=request.user
    ).order_by("-created_at")[:50]

    return render(
        request,
        "health_records/ai_assistant.html",
        {
            "conversations": conversations,
        },
    )


@login_required
@require_POST
def clear_ai_conversations_view(request):
    """
    Clear all past AI assistant interactions for the authenticated user.
    """
    AIConversation.objects.filter(patient=request.user).delete()
    messages.success(request, "Chat conversation history cleared.")
    return redirect("ai_assistant")