from io import BytesIO


def test_home_and_health(client):
    home = client.get("/")
    assert home.status_code == 200
    assert b"Text Summary Generator" in home.data
    assert home.headers["Content-Security-Policy"].startswith("default-src 'self'")
    assert client.get("/health").json == {"status": "ok"}


def test_json_text_success(client, fake_client):
    response = client.post("/api/summarize", json={"text": "This text is long enough to summarize and contains a useful point."})
    assert response.status_code == 200
    assert response.json["original"] == "This text is long enough to summarize and contains a useful point."
    assert response.json["summary"] == "A concise summary of the important details."
    assert response.json["stats"]["original_words"] > 0
    assert fake_client.calls[0]["model"] == "openai/gpt-oss-20b"
    assert "max_completion_tokens" in fake_client.calls[0]


def test_multipart_txt_success(client):
    response = client.post(
        "/api/summarize",
        data={"file": (BytesIO(b"A plain text document with enough words and characters to summarize."), "sample.TXT")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert "original" in response.json


def test_wrong_extension_is_rejected_before_provider_call(client, fake_client):
    response = client.post(
        "/api/summarize",
        data={"file": (BytesIO(b"This is not a permitted file, even though it is readable."), "notes.pdf")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert response.json["error"]["code"] == "invalid_type"
    assert fake_client.calls == []


def test_multiple_files_are_rejected(client):
    response = client.post(
        "/api/summarize",
        data={
            "file": [
                (BytesIO(b"first text file with enough content for validation."), "one.txt"),
                (BytesIO(b"second text file with enough content for validation."), "two.txt"),
            ]
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert response.json["error"]["code"] == "multiple_files"


def test_binary_disguised_as_txt_is_rejected(client, fake_client):
    response = client.post(
        "/api/summarize",
        data={"file": (BytesIO(b"%PDF-1.7 not a text file"), "fake.txt")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert response.json["error"]["code"] == "not_plain_text"
    assert fake_client.calls == []


def test_empty_short_and_missing_inputs_return_stable_errors(client):
    for payload, expected in [({}, "missing_input"), ({"text": "  "}, "empty_text"), ({"text": "too short"}, "text_too_short")]:
        response = client.post("/api/summarize", json=payload)
        assert response.status_code == 400
        assert response.json["error"]["code"] == expected


def test_text_over_limit_returns_413(client):
    response = client.post("/api/summarize", json={"text": "x" * (1_048_577)})
    assert response.status_code == 413
    assert response.json["error"]["code"] == "payload_too_large"


def test_provider_error_is_generic(client, fake_client):
    def fail(**_kwargs):
        raise RuntimeError("sensitive upstream details")

    fake_client.chat.completions.create = fail
    response = client.post("/api/summarize", json={"text": "This text is long enough to summarize and contains a useful point."})
    assert response.status_code == 502
    assert response.json["error"]["code"] == "summary_failed"
    assert "sensitive" not in response.get_data(as_text=True)


def test_no_configured_client_returns_503(monkeypatch, tmp_path):
    from app import create_app

    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("GROQ_ENV_FILE", str(tmp_path / "missing.env"))
    app = create_app({"TESTING": True, "GROQ_CLIENT": None})
    response = app.test_client().post("/api/summarize", json={"text": "This text is long enough to summarize and contains a useful point."})
    assert response.status_code == 503
    assert response.json["error"]["code"] == "service_unavailable"
