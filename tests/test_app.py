"""Test minimal WhyTranslate: tanpa API key asli, DeepL di-fake."""

import importlib
import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

import deepl


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("DEEPL_API_KEY", "")
    monkeypatch.delenv("ENABLE_DOCS", raising=False)
    if "app" in sys.modules:
        importlib.reload(sys.modules["app"])
    import app

    return TestClient(app.app)


def _with_fake_translator(monkeypatch, translator):
    import app

    monkeypatch.setattr(app, "API_KEY", "dummy-key")
    monkeypatch.setattr(app, "get_translator", lambda: translator)


class FakeTranslator:
    def __init__(self, result="Hello", detected="ID"):
        self.result = result
        self.detected = detected
        self.last_kwargs = None

    def translate_text(self, text, source_lang=None, target_lang="EN"):
        self.last_kwargs = {
            "text": text,
            "source_lang": source_lang,
            "target_lang": target_lang,
        }
        return SimpleNamespace(text=self.result, detected_source_lang=self.detected)

    def get_usage(self):
        return SimpleNamespace(
            character=SimpleNamespace(count=100, limit=500000),
            document=SimpleNamespace(count=0, limit=0),
        )


def test_health_tanpa_key(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "deepl_configured": False}


def test_index_ok(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "WhyTranslate" in res.text


def test_docs_mati_default(client):
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_translate_tanpa_key_503(client):
    res = client.post(
        "/translate", json={"text": "Halo", "target_lang": "EN"}
    )
    assert res.status_code == 503


def test_translate_bahasa_tidak_didukung_422(client):
    # Validasi jalan sebelum cek API key, jadi tetap 422.
    res = client.post(
        "/translate", json={"text": "Halo", "target_lang": "XX"}
    )
    assert res.status_code == 422


def test_translate_lebih_dari_750_karakter_422(client, monkeypatch):
    _with_fake_translator(monkeypatch, FakeTranslator())
    res = client.post(
        "/translate", json={"text": "x" * 751, "target_lang": "EN"}
    )
    assert res.status_code == 422


def test_translate_ok_dan_lang_dinormalisasi_uppercase(client, monkeypatch):
    fake = FakeTranslator(result="Hello", detected="ID")
    _with_fake_translator(monkeypatch, fake)
    res = client.post(
        "/translate",
        json={"text": "Halo", "source_lang": "id", "target_lang": "en"},
    )
    assert res.status_code == 200
    assert res.json() == {"translation": "Hello", "detected_lang": "ID"}
    # "id"/"en" huruf kecil dari client dinormalisasi ke ID/EN.
    assert fake.last_kwargs["source_lang"] == "ID"
    assert fake.last_kwargs["target_lang"] == "EN"


def test_usage_ok(client, monkeypatch):
    _with_fake_translator(monkeypatch, FakeTranslator())
    res = client.get("/usage")
    assert res.status_code == 200
    assert res.json()["character"] == {"used": 100, "limit": 500000}


@pytest.mark.parametrize(
    "exc, status, kata",
    [
        (deepl.AuthorizationException("no auth"), 502, "tidak valid"),
        (deepl.QuotaExceededException("quota"), 502, "Kuota"),
        (deepl.TooManyRequestsException("too many"), 429, "membatasi"),
        (deepl.ConnectionException("conn fail"), 502, "Tidak bisa terhubung"),
        (deepl.DeepLException("bad request", http_status_code=400), 400, "tidak didukung"),
    ],
)
def test_translate_error_deepl_dibedakan(client, monkeypatch, exc, status, kata):
    class RaisingTranslator(FakeTranslator):
        def translate_text(self, *args, **kwargs):
            raise exc

    _with_fake_translator(monkeypatch, RaisingTranslator())
    res = client.post(
        "/translate", json={"text": "Halo", "target_lang": "EN"}
    )
    assert res.status_code == status
    assert kata in res.json()["detail"]


def test_rate_limit_30_per_menit(monkeypatch):
    # Modul di-reload supaya hitungan rate limit mulai dari nol.
    monkeypatch.setenv("DEEPL_API_KEY", "dummy-key")
    monkeypatch.delenv("ENABLE_DOCS", raising=False)
    if "app" in sys.modules:
        importlib.reload(sys.modules["app"])
    import app

    monkeypatch.setattr(app, "get_translator", lambda: FakeTranslator())
    fresh = TestClient(app.app)
    codes = [
        fresh.post(
            "/translate", json={"text": "hi", "target_lang": "EN"}
        ).status_code
        for _ in range(31)
    ]
    assert codes.count(200) == 30
    assert codes[-1] == 429
