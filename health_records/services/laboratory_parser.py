import re


# Common laboratory units.
UNIT_PATTERN = (
    r"(?:mg/dL|g/dL|mmol/L|µmol/L|umol/L|"
    r"U/L|IU/L|mIU/L|ng/mL|pg/mL|"
    r"cells/uL|/uL|%|mm/hr)"
)


def parse_laboratory_text(text):
    """
    Extract structured laboratory results from OCR text.

    Returns a list of dictionaries containing:
    - test_name
    - value
    - unit
    - reference_range
    - status
    - raw_text
    """

    results = []

    if not text:
        return results

    lines = text.splitlines()

    for line in lines:
        line = line.strip()

        if not line:
            continue

        result = parse_laboratory_line(line)

        if result is not None:
            results.append(result)

    return results


def parse_laboratory_line(line):
    """
    Parse one OCR line containing a laboratory result.
    """

    pattern = rf"""
        ^
        (?P<test_name>.+?)
        \s+
        (?P<value>-?\d+(?:\.\d+)?)
        \s*
        (?P<status>High|Low|HIGH|LOW|Abnormal|ABNORMAL)?
        \s*
        (?P<reference>
            [<>]=?
            \s*
            \d+(?:\.\d+)?
        )?
        \s*
        (?P<unit>{UNIT_PATTERN})
        $
    """

    match = re.match(
        pattern,
        line,
        re.IGNORECASE | re.VERBOSE,
    )

    if not match:
        return None

    test_name = match.group("test_name").strip()
    value = match.group("value")
    status = match.group("status")
    reference = match.group("reference")
    unit = match.group("unit")

    if status:
        status = status.upper()

        if status == "ABNORMAL":
            status = "ABNORMAL"
        elif status == "HIGH":
            status = "HIGH"
        elif status == "LOW":
            status = "LOW"
    else:
        status = "UNKNOWN"

    if not reference:
        reference = ""

    return {
        "test_name": test_name,
        "value": float(value),
        "unit": unit,
        "reference_range": reference,
        "status": status,
        "raw_text": line,
    }