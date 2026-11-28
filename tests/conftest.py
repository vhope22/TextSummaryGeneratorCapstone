from types import SimpleNamespace

import pytest

from app import create_app


class FakeGroqClient:
    def __init__(self, response_text="A concise summary of the important details."):
        self.response_text = response_text
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.response_text))]
        )


@pytest.fixture

def fake_client():
    return FakeGroqClient()


@pytest.fixture

def app(fake_client):
    return create_app({"TESTING": True, "GROQ_CLIENT": fake_client})


@pytest.fixture

def client(app):
    return app.test_client()
