# Text Summary Generator

A single-page Flask app that accepts pasted text or one `.txt` file, validates it on the server, and summarizes it through Groq chat completions. It does not store submitted text or summaries.

## Requirements

- Python 3.11+
- A Groq API key from the Groq console

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements-dev.txt
```

Create `GroqAPI.env` in the project root (it is ignored by Git):

```dotenv
GROQ_API_KEY=your-real-key-here
GROQ_MODEL=openai/gpt-oss-20b
```

The application also accepts `GROQ_API_KEY` and `GROQ_MODEL` from the process environment. To use a different env file, set `GROQ_ENV_FILE=/path/to/file`.

Start the development server:

```bash
python run.py
```

Open <http://127.0.0.1:5000>. `GET /health` returns `{"status":"ok"}`. The interface and health route work without a key, but `/api/summarize` returns `503` until the key is configured.

## Test

```bash
pytest
```

The tests use a fake Groq client and do not make paid API calls.

## API

`POST /api/summarize` accepts either:

- `multipart/form-data` with one `file` field containing a `.txt` file; or
- `application/json` with exactly `{"text":"..."}`.

Success returns `original`, `summary`, and word-count/reduction `stats`. Validation errors return `{"error":{"code":"...","message":"..."}}` with an appropriate 400 or 413 status. Provider failures return a generic error; document text and credentials are not logged or returned.

## Production note

Do not expose Flask's development server in production. Run the app behind a production WSGI server, such as Gunicorn, with HTTPS, request timeouts, rate limits, and secret management configured by the deployment environment. The Groq API key must remain server-side.
