from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from .services.dashboard_service import get_patient_dashboard_data
from .forms import MedicalReportForm
from .models import MedicalReport
from .services.ocr import process_medical_report
from .services.trend_service import (
    get_available_laboratory_tests,
    get_laboratory_trend,
)

@login_required
def upload_medical_report(request):
    if request.method == "POST":
        form = MedicalReportForm(request.POST, request.FILES)

        if form.is_valid():
            report = form.save(commit=False)

            # The uploaded report belongs to the logged-in patient.
            report.patient = request.user
            report.save()

            process_medical_report(report)

            return redirect(
                "medical_report_detail",
                report_id=report.id,
            )

    else:
        form = MedicalReportForm()

    return render(
        request,
        "health_records/upload_report.html",
        {"form": form},
    )


@login_required
def medical_report_detail(request, report_id):
    report = MedicalReport.objects.get(
        id=report_id,
        patient=request.user,
    )

    laboratory_results = report.laboratory_results.all()

    return render(
        request,
        "health_records/report_detail.html",
        {
            "report": report,
            "laboratory_results": laboratory_results,
        },
    )


@login_required
def laboratory_trend(request):
    test_name = request.GET.get("test", "").strip()

    available_tests = get_available_laboratory_tests(
        request.user
    )

    trend_data = []

    if test_name:
        trend_data = get_laboratory_trend(
            request.user,
            test_name,
        )

    return render(
        request,
        "health_records/laboratory_trend.html",
        {
            "test_name": test_name,
            "trend_data": trend_data,
            "available_tests": available_tests,
        },
    )


@login_required
def patient_dashboard(request):
    dashboard_data = get_patient_dashboard_data(
        request.user
    )

    return render(
        request,
        "health_records/dashboard.html",
        {
            "dashboard": dashboard_data,
        },
    )