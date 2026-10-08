from .laboratory_parser import parse_laboratory_text
from ..models import LaboratoryResult


def create_laboratory_results(report):
    """
    Parse a completed medical report and save
    structured laboratory results.

    Existing results for the same report are removed
    before recreating them.
    """

    if not report.extracted_text:
        return []

    # Remove previously extracted results for this report.
    LaboratoryResult.objects.filter(
        source_report=report
    ).delete()

    parsed_results = parse_laboratory_text(
        report.extracted_text
    )

    laboratory_results = []

    for result in parsed_results:
        laboratory_result = LaboratoryResult.objects.create(
            source_report=report,
            test_name=result["test_name"],
            value=result["value"],
            unit=result["unit"],
            reference_range=result["reference_range"],
            status=result["status"],
            result_date=report.report_date,
            raw_text=result["raw_text"],
        )

        laboratory_results.append(laboratory_result)

    return laboratory_results