from types import SimpleNamespace

from app.summarizer import _split_chunks, summarize_text


class SequencedClient:
    def __init__(self):
        self.outputs = iter(["First partial.", "Second partial.", "Combined summary."])
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=next(self.outputs)))]
        )


def test_split_chunks_preserves_source_order_and_text():
    text = ("alpha beta gamma delta. " * 1000).strip()
    chunks = _split_chunks(text, limit=1200)
    assert len(chunks) > 1
    assert "".join(chunks).replace(" ", "") in text.replace(" ", "")
    assert chunks[0].startswith("alpha")


def test_long_source_is_summarized_in_chunks_then_combined():
    client = SequencedClient()
    text = "A sentence with enough detail. " * 2000
    summary = summarize_text(text, client, "openai/gpt-oss-20b")
    assert summary == "Combined summary."
    assert len(client.calls) >= 3
    assert client.calls[-1]["messages"][1]["content"].startswith("Combine these partial summaries")


def test_short_valid_source_uses_one_groq_request():
    client = SequencedClient()
    summary = summarize_text("This is a short source document that should summarize.", client, "test-model")
    assert summary == "First partial."
    assert len(client.calls) == 1
