from django.urls import path

from .views import (
    ai_assistant_view,
    caregiver_dashboard,
    clear_ai_conversations_view,
    emergency_summary,
    generate_report_analysis_view,
    laboratory_result_create,
    laboratory_result_delete,
    laboratory_result_list,
    laboratory_result_update,
    laboratory_trend,
    medical_history_create,
    medical_history_delete,
    medical_history_list,
    medical_history_update,
    medical_report_delete,
    medical_report_detail,
    medical_report_list,
    medication_create,
    medication_delete,
    medication_list,
    medication_toggle_status,
    medication_update,
    patient_dashboard,
    professional_dashboard,
    upload_medical_report,
)

urlpatterns = [
    # Dashboard
    path("dashboard/", patient_dashboard, name="patient_dashboard"),

    # Medical History CRUD
    path("history/", medical_history_list, name="medical_history_list"),
    path("history/patient/<int:patient_id>/", medical_history_list, name="patient_medical_history_list"),
    path("history/add/", medical_history_create, name="medical_history_create"),
    path("history/<int:pk>/edit/", medical_history_update, name="medical_history_update"),
    path("history/<int:pk>/delete/", medical_history_delete, name="medical_history_delete"),

    # Medications CRUD
    path("medications/", medication_list, name="medication_list"),
    path("medications/patient/<int:patient_id>/", medication_list, name="patient_medication_list"),
    path("medications/add/", medication_create, name="medication_create"),
    path("medications/<int:pk>/edit/", medication_update, name="medication_update"),
    path("medications/<int:pk>/toggle/", medication_toggle_status, name="medication_toggle_status"),
    path("medications/<int:pk>/delete/", medication_delete, name="medication_delete"),

    # Medical Reports
    path("reports/", medical_report_list, name="medical_report_list"),
    path("reports/patient/<int:patient_id>/", medical_report_list, name="patient_medical_report_list"),
    path("upload/", upload_medical_report, name="upload_medical_report"),
    path("reports/<int:report_id>/", medical_report_detail, name="medical_report_detail"),
    path("reports/<int:report_id>/delete/", medical_report_delete, name="medical_report_delete"),
    path("reports/<int:report_id>/analyze/", generate_report_analysis_view, name="generate_report_analysis"),

    # AI Health Assistant (Chat)
    path("assistant/", ai_assistant_view, name="ai_assistant"),
    path("assistant/clear/", clear_ai_conversations_view, name="clear_ai_conversations"),

    # Laboratory Results CRUD & Trends
    path("laboratories/", laboratory_result_list, name="laboratory_result_list"),
    path("laboratories/patient/<int:patient_id>/", laboratory_result_list, name="patient_laboratory_result_list"),
    path("laboratories/add/", laboratory_result_create, name="laboratory_result_create"),
    path("reports/<int:report_id>/laboratories/add/", laboratory_result_create, name="report_laboratory_result_create"),
    path("laboratories/<int:pk>/edit/", laboratory_result_update, name="laboratory_result_update"),
    path("laboratories/<int:pk>/delete/", laboratory_result_delete, name="laboratory_result_delete"),
    path("trends/", laboratory_trend, name="laboratory_trend"),
    path("trends/patient/<int:patient_id>/", laboratory_trend, name="patient_laboratory_trend"),

    # Emergency Health Summary
    path("emergency/", emergency_summary, name="emergency_summary"),
    path("emergency/patient/<int:patient_id>/", emergency_summary, name="patient_emergency_summary"),

    # Role Dashboards
    path("caregiver/", caregiver_dashboard, name="caregiver_dashboard"),
    path("professional/", professional_dashboard, name="professional_dashboard"),
]