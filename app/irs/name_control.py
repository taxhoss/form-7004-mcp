"""IRS 4-character Business Name Control derivation (IRS Pub. 4163 rules)."""

import re

# IRS Name Control allows only uppercase A-Z, 0-9, hyphen (-), and ampersand (&).
_ALLOWED_NC_CHARS_RE = re.compile(r"[^A-Z0-9&-]")
_VALID_OVERRIDE_RE = re.compile(r"^[A-Z0-9&-]{1,4}$")
_DBA_SPLIT_RE = re.compile(r"\b(?:D/?B/?A|DOING\s+BUSINESS\s+AS)\b", re.IGNORECASE)
_SPACE_RE = re.compile(r"\s+")


def derive_business_name_control(entity_name: str, form_code: str = "09") -> tuple[str, list[str]]:
    """
    Derive the 1-to-4 character IRS Business Name Control from a legal entity name
    following IRS Pub. 4163 / Modernized e-File (MeF) Name Control rules.

    Key IRS rules implemented:
    - Strip trailing DBA / Doing Business As portion when deriving (and emit a warning).
    - Omit leading 'THE' ONLY when followed by 2 or more words (3+ words total).
      Keep 'THE' when the entire name is just 2 words (e.g. 'The Company' -> 'THEC').
    - Remove spaces and all characters except A-Z, 0-9, hyphen (-), and ampersand (&).
    - Take the first 4 remaining characters.

    Returns:
        (name_control, warnings)
    """
    warnings: list[str] = []
    cleaned = _SPACE_RE.sub(" ", (entity_name or "").strip()).upper()

    if not cleaned:
        return "", warnings

    # Handle DBA / D/B/A in entity name
    if _DBA_SPLIT_RE.search(cleaned):
        legal_part = _DBA_SPLIT_RE.split(cleaned, maxsplit=1)[0].strip(" ,;-")
        if legal_part:
            cleaned = legal_part
        warnings.append(
            "Entity name includes 'DBA'. IRS MeF expects your exact legal name from IRS Letter CP-575 "
            "or Form SS-4; verify the derived Name Control against your IRS notice."
        )

    # Apply the IRS 'THE' rule: drop leading 'THE' only if followed by more than one word (3+ words total).
    words = cleaned.split(" ")
    if len(words) >= 3 and words[0] == "THE":
        cleaned = " ".join(words[1:])

    # Strip spaces and all characters other than A-Z, 0-9, -, &
    condensed = _ALLOWED_NC_CHARS_RE.sub("", cleaned)
    derived = condensed[:4]

    # Helpful caution for Partnerships with personal-looking names (e.g. 'John Smith & Jane Doe')
    if form_code == "09" and "&" in cleaned and not any(
        suffix in words for suffix in ("LLC", "LP", "LLP", "LLLP", "PARTNERS", "PARTNERSHIP", "VENTURES", "GROUP", "CAPITAL", "HOLDINGS")
    ):
        warnings.append(
            "For partnerships named after individuals (e.g., 'John Smith & Jane Doe'), IRS sometimes assigns "
            "the first partner's last name as the Name Control. Verify against IRS Letter CP-575 or a prior Form 1065."
        )

    return derived, warnings


def validate_name_control_override(override: str) -> tuple[bool, str]:
    """Validate a caller-supplied IRS Name Control override."""
    normalized = (override or "").strip().upper()
    return bool(_VALID_OVERRIDE_RE.match(normalized)), normalized
