from accounts.models import PatientProfile

from ..models import (
    LaboratoryResult,
    MedicalHistory,
    MedicalReport,
    Medication,
)


def get_patient_dashboard_data(patient):
    """
    Collect the main health information required
    for the patient dashboard.
    """

    try:
        patient_profile = patient.patient_profile
    except PatientProfile.DoesNotExist:
        patient_profile = None

    medical_history = (
        MedicalHistory.objects
        .filter(patient=patient)
        .order_by("-event_date", "-created_at")
    )

    active_medications = (
        Medication.objects
        .filter(
            patient=patient,
            is_active=True,
        )
        .order_by("-created_at")
    )

    recent_reports = (
        MedicalReport.objects
        .filter(patient=patient)
        .order_by("-report_date", "-created_at")[:5]
    )

    recent_laboratory_results = (
        LaboratoryResult.objects
        .filter(
            source_report__patient=patient,
        )
        .select_related("source_report")
        .order_by("-result_date", "-created_at")[:10]
    )

    return {
        "patient_profile": patient_profile,
        "medical_history": medical_history,
        "active_medications": active_medications,
        "recent_reports": recent_reports,
        "recent_laboratory_results": recent_laboratory_results,
    }