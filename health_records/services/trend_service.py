import numpy as np
import pandas as pd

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
            "id": result.id,
            "date": result.result_date.isoformat(),
            "value": float(result.value),
            "unit": result.unit,
            "reference_range": result.reference_range,
            "status": result.status,
            "source_report_id": result.source_report_id,
        }
        for result in results
    ]


def calculate_trend_statistics(trend_data):
    """
    Compute statistical trend metrics (slope, percentage change, direction,
    min, max, average) across chronological laboratory results using Pandas/NumPy.
    """
    if not trend_data:
        return None

    if len(trend_data) == 1:
        single = trend_data[0]
        return {
            "count": 1,
            "current_value": single["value"],
            "previous_value": None,
            "min_value": single["value"],
            "max_value": single["value"],
            "avg_value": single["value"],
            "percentage_change": 0.0,
            "direction": "stable",
            "slope": 0.0,
            "unit": single.get("unit", ""),
            "summary": (
                f"Single recorded measurement of {single['value']} {single.get('unit', '')}. "
                "Additional lab reports over time will enable trend detection."
            ),
        }

    df = pd.DataFrame(trend_data)
    values = df["value"].to_numpy(dtype=float)

    current_val = float(values[-1])
    previous_val = float(values[-2])
    min_val = float(np.min(values))
    max_val = float(np.max(values))
    avg_val = round(float(np.mean(values)), 2)

    # Percentage change between the last two readings
    if previous_val != 0:
        pct_change = round(((current_val - previous_val) / abs(previous_val)) * 100, 1)
    else:
        pct_change = 0.0

    # Linear slope across all observations
    x_indices = np.arange(len(values))
    slope = round(float(np.polyfit(x_indices, values, 1)[0]), 3)

    # Trend direction based on overall progression
    if slope > 0.05 or pct_change > 5.0:
        direction = "increasing"
        direction_label = "an upward (increasing)"
    elif slope < -0.05 or pct_change < -5.0:
        direction = "decreasing"
        direction_label = "a downward (decreasing)"
    else:
        direction = "stable"
        direction_label = "a relatively stable"

    unit = trend_data[0].get("unit", "")
    summary = (
        f"Across {len(trend_data)} readings, values exhibit {direction_label} pattern "
        f"(slope: {slope:+.2f}, change from previous: {pct_change:+.1f}%). "
        f"Latest reading is {current_val} {unit} compared to {previous_val} {unit} previously. "
        "Laboratory values should always be evaluated in clinical context by a qualified physician."
    )

    return {
        "count": len(trend_data),
        "current_value": current_val,
        "previous_value": previous_val,
        "min_value": min_val,
        "max_value": max_val,
        "avg_value": avg_val,
        "percentage_change": pct_change,
        "direction": direction,
        "slope": slope,
        "unit": unit,
        "summary": summary,
    }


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