"""Page, summarize API, and health-check routes."""

from __future__ import annotations

import logging

from flask import Blueprint, current_app, jsonify, render_template, request
from werkzeug.exceptions import BadRequest

from app.summarizer import SummaryGenerationError, summarize_text
from app.validation import InputValidationError, MAX_BYTES as MAX_UPLOAD_BYTES, validate_text, validate_upload

bp = Blueprint("main", __name__)
logger = logging.getLogger(__name__)


def _error(code: str, message: str, status: int):
    return jsonify(error={"code": code, "message": message}), status


@bp.get("/")
def index():
    """Serve the single-page interface."""
    return render_template("index.html")


@bp.get("/health")
def health():
    """Report that the process is up, independent of provider credentials."""
    return jsonify(status="ok"), 200


@bp.post("/api/summarize")
def summarize():
    """Validate submitted text or a .txt file and return a Groq summary."""
    try:
        text = _read_input()
    except InputValidationError as exc:
        return _error(exc.code, exc.message, exc.status_code)
    except BadRequest:
        return _error("invalid_json", "The request body could not be read.", 400)

    client = current_app.config.get("GROQ_CLIENT")
    if client is None:
        return _error(
            "service_unavailable",
            "The summarizer is not configured. Please try again later.",
            503,
        )

    try:
        summary = summarize_text(text, client, current_app.config["GROQ_MODEL"])
    except SummaryGenerationError as exc:
        # Never log document contents, credentials, or upstream exception text.
        cause_name = type(exc.__cause__).__name__ if exc.__cause__ else type(exc).__name__
        logger.warning("Groq summary request failed (%s)", cause_name)
        return _error(
            "summary_failed",
            "Something went wrong while summarizing. Try again.",
            502,
        )
    except Exception as exc:  # protect the API boundary from unexpected failures
        logger.error("Unexpected summary route failure (%s)", type(exc).__name__)
        return _error(
            "summary_failed",
            "Something went wrong while summarizing. Try again.",
            500,
        )

    original_words = len(text.split())
    summary_words = len(summary.split())
    reduction = round((original_words - summary_words) / original_words * 100)
    return jsonify(
        original=text,
        summary=summary,
        stats={
            "original_words": original_words,
            "summary_words": summary_words,
            "reduction_percent": reduction,
        },
    ), 200


def _read_input() -> str:
    """Read exactly one supported input source and validate request shape."""
    if request.is_json:
        payload = request.get_json(silent=False)
        if not isinstance(payload, dict):
            raise InputValidationError("invalid_input", "Send a JSON object with a text field.")
        if not payload:
            raise InputValidationError("missing_input", "Choose a .txt file or add some text.")
        if set(payload) != {"text"}:
            raise InputValidationError("invalid_input", "Send a JSON object with a text field.")
        return validate_text(payload["text"])

    if request.mimetype not in {"multipart/form-data", "application/x-www-form-urlencoded"}:
        if not request.mimetype and not request.get_data(cache=True):
            raise InputValidationError("missing_input", "Choose a .txt file or add some text.")
        raise InputValidationError(
            "unsupported_media_type",
            "Send pasted text as JSON or a .txt file as multipart form data.",
            415,
        )

    unexpected_file_keys = set(request.files) - {"file"}
    unexpected_form_keys = set(request.form) - {"text"}
    if unexpected_file_keys or unexpected_form_keys:
        raise InputValidationError("invalid_input", "Only the file or text input is accepted.")

    files = request.files.getlist("file")
    text_values = request.form.getlist("text")
    if len(files) > 1:
        raise InputValidationError("multiple_files", "Please add one .txt file at a time.")
    if files and text_values and any(value for value in text_values):
        raise InputValidationError(
            "multiple_inputs", "Submit one file or pasted text at a time."
        )
    if files:
        uploaded = files[0]
        if not uploaded.filename:
            raise InputValidationError("missing_input", "Choose a .txt file or add some text.")
        raw = uploaded.stream.read(MAX_UPLOAD_BYTES + 1)
        return validate_upload(uploaded.filename, raw)
    if len(text_values) > 1:
        raise InputValidationError("invalid_input", "Submit one text field at a time.")
    if text_values:
        return validate_text(text_values[0])
    raise InputValidationError("missing_input", "Choose a .txt file or add some text.")

