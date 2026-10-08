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
    except (PatientProfile.DoesNotExist, AttributeError):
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

    # Compute high-level dashboard metrics safely
    total_reports_count = MedicalReport.objects.filter(patient=patient).count()
    active_medications_count = active_medications.count()
    medical_history_count = medical_history.count()
    total_lab_results_count = LaboratoryResult.objects.filter(source_report__patient=patient).count()
    
    abnormal_lab_results_count = LaboratoryResult.objects.filter(
        source_report__patient=patient,
        status__in=[
            LaboratoryResult.ResultStatus.HIGH,
            LaboratoryResult.ResultStatus.LOW,
            LaboratoryResult.ResultStatus.ABNORMAL,
        ],
    ).count()

    has_emergency_contact = bool(
        patient_profile
        and patient_profile.emergency_contact_name
        and patient_profile.emergency_contact_phone
    )

    # Calculate profile completeness
    profile_fields = [
        patient_profile and patient_profile.date_of_birth,
        patient_profile and patient_profile.gender,
        patient_profile and patient_profile.blood_group and patient_profile.blood_group != "UNKNOWN",
        patient_profile and patient_profile.height,
        patient_profile and patient_profile.weight,
        has_emergency_contact,
    ] if patient_profile else []
    
    profile_completion_pct = int((sum(1 for f in profile_fields if f) / 6.0) * 100) if patient_profile else 0

    return {
        "patient": patient,
        "patient_profile": patient_profile,
        "medical_history": medical_history,
        "active_medications": active_medications,
        "recent_reports": recent_reports,
        "recent_laboratory_results": recent_laboratory_results,
        "total_reports_count": total_reports_count,
        "active_medications_count": active_medications_count,
        "medical_history_count": medical_history_count,
        "total_lab_results_count": total_lab_results_count,
        "abnormal_lab_results_count": abnormal_lab_results_count,
        "has_emergency_contact": has_emergency_contact,
        "profile_completion_pct": profile_completion_pct,
    }