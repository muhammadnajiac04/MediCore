from django.urls import path

from .views import (
    upload_medical_report,
    medical_report_detail,
    laboratory_trend,
    patient_dashboard,
)

urlpatterns = [
    path(
        "dashboard/",
        patient_dashboard,
        name="patient_dashboard",
    ),
    path(
        "upload/",
        upload_medical_report,
        name="upload_medical_report",
    ),
    path(
        "reports/<int:report_id>/",
        medical_report_detail,
        name="medical_report_detail",
    ),
    path(
        "trends/",
        laboratory_trend,
        name="laboratory_trend",
    ),
]