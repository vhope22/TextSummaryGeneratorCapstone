"""Server-side validation for pasted text and uploaded .txt files."""

from __future__ import annotations

import re

MAX_BYTES = 1_048_576
MIN_CHARS = 20


class InputValidationError(ValueError):
    """A user-facing validation failure with a stable API code and status."""

    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


_BINARY_SIGNATURES = (
    b"%PDF-",
    b"\x89PNG\r\n\x1a\n",
    b"\xff\xd8\xff",
    b"GIF87a",
    b"GIF89a",
    b"PK\x03\x04",
    b"Rar!\x1a\x07",
    b"\x1f\x8b",
    b"\x00\x00\x01\x00",
)


def _normalize(text: str) -> str:
    text = text.removeprefix("\ufeff")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def _validate_normalized_text(text: str) -> str:
    if not text:
        raise InputValidationError("empty_text", "Add some text to summarize.")

    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", text):
        raise InputValidationError(
            "not_plain_text", "This file could not be read as plain text."
        )

    try:
        byte_count = len(text.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise InputValidationError(
            "not_plain_text", "This file could not be read as plain text."
        ) from exc

    if byte_count > MAX_BYTES:
        raise InputValidationError(
            "payload_too_large",
            "This input is larger than 1 MB. Choose a smaller .txt file or paste less text.",
            413,
        )

    if len(text) < MIN_CHARS:
        raise InputValidationError(
            "text_too_short", "Enter at least 20 characters so there is enough text to summarize."
        )
    return text


def validate_text(text: str) -> str:
    """Normalize pasted text and enforce plain-text, size, and length rules."""
    if not isinstance(text, str):
        raise InputValidationError("invalid_input", "Text input must be a string.")
    return _validate_normalized_text(_normalize(text))


def validate_upload(filename: str, raw: bytes) -> str:
    """Validate one upload and return its normalized UTF-8 text."""
    if not isinstance(filename, str) or not filename.lower().endswith(".txt"):
        raise InputValidationError("invalid_type", "Only .txt files are allowed.")
    if not isinstance(raw, (bytes, bytearray)):
        raise InputValidationError("not_plain_text", "This file could not be read as plain text.")
    if len(raw) > MAX_BYTES:
        raise InputValidationError(
            "payload_too_large",
            "This file is larger than 1 MB. Choose a smaller .txt file.",
            413,
        )
    if b"\x00" in raw or any(raw.startswith(signature) for signature in _BINARY_SIGNATURES):
        raise InputValidationError(
            "not_plain_text", "This file could not be read as plain text."
        )

    try:
        decoded = bytes(raw).decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InputValidationError(
            "not_plain_text", "This file could not be read as plain text."
        ) from exc

    return _validate_normalized_text(_normalize(decoded))
