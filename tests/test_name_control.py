import pytest

from app.irs.name_control import derive_business_name_control, validate_name_control_override


@pytest.mark.parametrize(
    "entity_name,expected",
    [
        ("Acme Ventures LLC", "ACME"),
        ("The Meadowbrook Company", "MEAD"),   # 3 words starting with THE -> drop THE
        ("The Acme Corp", "ACME"),             # 3 words starting with THE -> drop THE
        ("The Company", "THEC"),               # 2 words starting with THE -> KEEP THE
        ("The Garage", "THEG"),                # 2 words starting with THE -> KEEP THE
        ("O'Connor & Sons Inc.", "OCON"),      # apostrophe stripped
        ("A.B.C. Holdings LLC", "ABCH"),       # periods stripped
        ("M&M Ventures LLC", "M&MV"),          # ampersand preserved
        ("Co-Op Tech Inc", "CO-O"),            # hyphen preserved
        ("123 Main Street LLC", "123M"),       # digits preserved
        ("AB", "AB"),                          # short legal name
    ],
)
def test_irs_name_control_derivation(entity_name: str, expected: str) -> None:
    derived, _ = derive_business_name_control(entity_name, form_code="12")
    assert derived == expected


def test_dba_name_control_strips_dba_and_warns() -> None:
    derived, warnings = derive_business_name_control("Acme Holdings LLC DBA Cool Tacos", form_code="09")
    assert derived == "ACME"
    assert any("DBA" in w for w in warnings)


def test_individual_partnership_emits_caution() -> None:
    derived, warnings = derive_business_name_control("John Smith & Jane Doe", form_code="09")
    assert derived == "JOHN"
    assert any("CP-575" in w for w in warnings)


def test_override_validation() -> None:
    assert validate_name_control_override("acme") == (True, "ACME")
    assert validate_name_control_override("M&M-") == (True, "M&M-")
    assert validate_name_control_override("TOOLONG")[0] is False
    assert validate_name_control_override("AC ME")[0] is False
