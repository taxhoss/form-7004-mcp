"""IRS Employer Identification Number (EIN) format and prefix validation."""

import re

# Official IRS valid 2-digit EIN prefixes (irs.gov: How EINs are Assigned and Valid EIN Prefixes)
VALID_EIN_PREFIXES: frozenset[str] = frozenset(
    {
        # 01-06
        "01", "02", "03", "04", "05", "06",
        # 10-16
        "10", "11", "12", "13", "14", "15", "16",
        # 20-27
        "20", "21", "22", "23", "24", "25", "26", "27",
        # 30-48
        "30", "31", "32", "33", "34", "35", "36", "37", "38", "39",
        "40", "41", "42", "43", "44", "45", "46", "47", "48",
        # 50-68
        "50", "51", "52", "53", "54", "55", "56", "57", "58", "59",
        "60", "61", "62", "63", "64", "65", "66", "67", "68",
        # 71-77
        "71", "72", "73", "74", "75", "76", "77",
        # 80-88
        "80", "81", "82", "83", "84", "85", "86", "87", "88",
        # 90-95
        "90", "91", "92", "93", "94", "95",
        # 98-99
        "98", "99",
    }
)

_EIN_FORMAT_RE = re.compile(r"^\s*(\d{2})-?(\d{7})\s*$")


def validate_ein(raw_ein: str) -> tuple[bool, str | None, str | None, str | None]:
    """
    Validate and normalize a US Employer Identification Number (EIN).

    Returns:
        (is_valid, normalized_ein, error_code, error_message)
    """
    match = _EIN_FORMAT_RE.match(raw_ein or "")
    if not match:
        return (
            False,
            None,
            "INVALID_EIN_FORMAT",
            "EIN must be exactly 9 digits in XX-XXXXXXX or XXXXXXXXX format.",
        )

    prefix, suffix = match.group(1), match.group(2)
    normalized = f"{prefix}-{suffix}"

    if prefix not in VALID_EIN_PREFIXES:
        return (
            False,
            normalized,
            "INVALID_EIN_PREFIX",
            f"EIN prefix '{prefix}' is not issued by the IRS. Double-check your IRS Letter CP-575 or Form SS-4.",
        )

    if suffix == "0000000":
        return (
            False,
            normalized,
            "INVALID_EIN_SUFFIX",
            "EIN cannot end in 0000000.",
        )

    return True, normalized, None, None
