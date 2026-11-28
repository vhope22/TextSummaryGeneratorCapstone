"""Application factory for Text Summary Generator."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask

def create_app(test_config: dict | None = None) -> Flask:
    app_root = Path(__file__).resolve().parent
    project_root = app_root.parent

    configured_env_file = os.environ.get("GROQ_ENV_FILE")
    if configured_env_file:
        env_file = Path(configured_env_file)
        if not env_file.is_absolute():
            env_file = project_root / env_file
    else:
        candidates = (
            project_root / "GroqAPI.env",
            app_root / "GroqAPI.env",
            app_root / "templates" / "GroqAPI.env",
        )
        env_file = next(
            (candidate for candidate in candidates if candidate.is_file()),
            candidates[0],
        )

    load_dotenv(dotenv_path=env_file, override=False)

    app = Flask(__name__)
    app.config.from_mapping(
        MAX_CONTENT_LENGTH=1_048_576 + 65_536,
        MAX_INPUT_BYTES=1_048_576,
        GROQ_MODEL=os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b"),
        GROQ_CLIENT=None,
    )
    if test_config:
        app.config.update(test_config)

    if app.config.get("GROQ_CLIENT") is None:
        api_key = os.environ.get("GROQ_API_KEY")
        if api_key:
            from groq import Groq

            app.config["GROQ_CLIENT"] = Groq(api_key=api_key)

    from app.routes import bp

    app.register_blueprint(bp)

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; object-src 'none'; base-uri 'self'; "
            "form-action 'self'; frame-ancestors 'none'",
        )
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.errorhandler(413)
    def request_too_large(_error):
        from flask import jsonify

        return jsonify(
            error={
                "code": "payload_too_large",
                "message": (
                    "This input is larger than 1 MB. "
                    "Choose a smaller .txt file or paste less text."
                ),
            }
        ), 413

    return app