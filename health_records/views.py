from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.permissions import has_patient_access
from .forms import MedicalHistoryForm, MedicalReportForm, MedicationForm
from .models import LaboratoryResult, MedicalHistory, MedicalReport, Medication
from .services.dashboard_service import get_patient_dashboard_data
from .services.ocr import process_medical_report
from .services.trend_service import (
    get_available_laboratory_tests,
    get_laboratory_trend,
)


@login_required
def patient_dashboard(request):
    dashboard_data = get_patient_dashboard_data(request.user)
    return render(
        request,
        "health_records/dashboard.html",
        {"dashboard": dashboard_data},
    )


# ============================================================
# MEDICAL HISTORY CRUD
# ============================================================

@login_required
def medical_history_list(request, patient_id=None):
    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_medical_history"):
            messages.error(request, "Access denied to patient's medical history.")
            return redirect("patient_dashboard")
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
    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_medications"):
            messages.error(request, "Access denied to patient's medications.")
            return redirect("patient_dashboard")
        patient = target_patient
        is_owner = False
    else:
        patient = request.user
        is_owner = True

    active_medications = Medication.objects.filter(
        patient=patient, is_active=True
    ).order_by("-created_at")
    inactive_medications = Medication.objects.filter(
        patient=patient, is_active=False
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
    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_reports"):
            messages.error(request, "Access denied to patient's reports.")
            return redirect("patient_dashboard")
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

            if report.ocr_status == MedicalReport.OCRStatus.COMPLETED:
                messages.success(request, "Report uploaded and successfully parsed by OCR.")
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
            messages.error(request, "You do not have authorization to view this medical report.")
            return redirect("patient_dashboard")

    laboratory_results = report.laboratory_results.all()

    return render(
        request,
        "health_records/report_detail.html",
        {
            "report": report,
            "laboratory_results": laboratory_results,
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
    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_lab_results"):
            messages.error(request, "Access denied to patient's laboratory results.")
            return redirect("patient_dashboard")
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
def laboratory_trend(request, patient_id=None):
    if patient_id and patient_id != request.user.id:
        target_patient = get_object_or_404(User, id=patient_id, role=User.Role.PATIENT)
        if not has_patient_access(request.user, target_patient, "view_health_trends"):
            messages.error(request, "Access denied to patient's health trends.")
            return redirect("patient_dashboard")
        patient = target_patient
    else:
        patient = request.user

    test_name = request.GET.get("test", "").strip()
    available_tests = get_available_laboratory_tests(patient)
    trend_data = []

    if test_name:
        trend_data = get_laboratory_trend(patient, test_name)

    return render(
        request,
        "health_records/laboratory_trend.html",
        {
            "patient": patient,
            "test_name": test_name,
            "trend_data": trend_data,
            "available_tests": available_tests,
        },
    )