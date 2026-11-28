import pytest

from app.validation import InputValidationError, MAX_BYTES, validate_text, validate_upload


VALID_TEXT = "This is enough plain text to pass the minimum length check."


def test_upload_accepts_uppercase_extension_and_normalizes_bom_and_newlines():
    result = validate_upload("notes.TXT", b"\xef\xbb\xbf  First line.\r\nSecond line.  ")
    assert result == "First line.\nSecond line."


@pytest.mark.parametrize("filename", ["document.pdf", "notes.md", "no-extension", "file.txt.exe"])
def test_upload_rejects_wrong_extension(filename):
    with pytest.raises(InputValidationError) as error:
        validate_upload(filename, VALID_TEXT.encode())
    assert error.value.code == "invalid_type"


def test_upload_rejects_oversized_bytes():
    with pytest.raises(InputValidationError) as error:
        validate_upload("large.txt", b"a" * (MAX_BYTES + 1))
    assert error.value.code == "payload_too_large"
    assert error.value.status_code == 413


@pytest.mark.parametrize("raw", [b"\xff\xfe\x00\x00", b"\x89PNG\r\n\x1a\n", b"bad\x00text"])
def test_upload_rejects_binary_content(raw):
    with pytest.raises(InputValidationError) as error:
        validate_upload("renamed.txt", raw)
    assert error.value.code == "not_plain_text"


def test_upload_rejects_invalid_utf8():
    with pytest.raises(InputValidationError) as error:
        validate_upload("invalid.txt", b"text \xff invalid")
    assert error.value.code == "not_plain_text"


def test_empty_and_short_text_have_distinct_errors():
    with pytest.raises(InputValidationError) as empty:
        validate_text(" \n ")
    assert empty.value.code == "empty_text"
    with pytest.raises(InputValidationError) as short:
        validate_text("short")
    assert short.value.code == "text_too_short"


def test_pasted_text_is_normalized_and_limited_by_utf8_bytes():
    assert validate_text("\ufeff  " + VALID_TEXT + "  ") == VALID_TEXT
    with pytest.raises(InputValidationError) as error:
        validate_text("a" * (MAX_BYTES + 1))
    assert error.value.code == "payload_too_large"
