from ..models import LaboratoryResult


def get_laboratory_trend(patient, test_name):
    """
    Return historical laboratory results for a specific
    patient and laboratory test.

    Results are ordered chronologically from oldest to newest.
    """

    results = (
        LaboratoryResult.objects
        .filter(
            source_report__patient=patient,
            test_name=test_name,
            value__isnull=False,
            result_date__isnull=False,
        )
        .order_by("result_date")
    )

    return [
        {
            "date": result.result_date.isoformat(),
            "value": float(result.value),
            "unit": result.unit,
            "status": result.status,
        }
        for result in results
    ]




def get_available_laboratory_tests(patient):
    """
    Return unique laboratory test names available
    for the specified patient.
    """

    return list(
        LaboratoryResult.objects
        .filter(
            source_report__patient=patient,
        )
        .values_list(
            "test_name",
            flat=True,
        )
        .distinct()
        .order_by("test_name")
    )