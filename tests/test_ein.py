import pytest

from app.irs.ein import validate_ein


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("12-3456789", "12-3456789"),
        ("123456789", "12-3456789"),
        (" 84-1234567 ", "84-1234567"),
        ("01-9876543", "01-9876543"),
        ("99-0000001", "99-0000001"),
    ],
)
def test_valid_eins(raw: str, expected: str) -> None:
    ok, normalized, code, msg = validate_ein(raw)
    assert ok is True
    assert normalized == expected
    assert code is None
    assert msg is None


@pytest.mark.parametrize(
    "bad_prefix",
    ["00", "07", "08", "09", "17", "18", "19", "28", "29", "49", "69", "70", "78", "79", "89", "96", "97"],
)
def test_invalid_irs_ein_prefixes(bad_prefix: str) -> None:
    ok, _, code, _ = validate_ein(f"{bad_prefix}-1234567")
    assert ok is False
    assert code == "INVALID_EIN_PREFIX"


@pytest.mark.parametrize("bad_ein", ["12-345678", "12-34567890", "AB-1234567", "", "123-456789"])
def test_invalid_ein_formats(bad_ein: str) -> None:
    ok, _, code, _ = validate_ein(bad_ein)
    assert ok is False
    assert code == "INVALID_EIN_FORMAT"


def test_all_zero_suffix_rejected() -> None:
    ok, _, code, _ = validate_ein("12-0000000")
    assert ok is False
    assert code == "INVALID_EIN_SUFFIX"
