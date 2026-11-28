"""DeepL translate service: HTTP API + web UI berbasis FastAPI."""

import logging
import os
import threading
import time
from collections import defaultdict, deque
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.base import BaseHTTPMiddleware

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

API_KEY = os.environ.get("DEEPL_API_KEY", "").strip()
# Docs (/docs, /redoc, /openapi.json) mati secara default supaya tidak
# terbuka di deployment publik. Nyalakan hanya untuk dev lokal:
# ENABLE_DOCS=1 uvicorn app:app
ENABLE_DOCS = os.environ.get("ENABLE_DOCS", "").strip() == "1"

# Batas karakter: sama dengan UI (textarea maxlength=750 di index.html).
# Jangan naikkan sepihak di satu sisi saja, kuota DeepL yang kena.
MAX_CHARS = 750

# Bahasa yang ada di dropdown UI. Validasi di server supaya request
# langsung ke API (mis. curl dengan target_lang=XX) ditolak 422, bukan
# dilempar ke DeepL lalu pulang 502 generik.
SUPPORTED_LANGS = frozenset(
    {
        "BG", "CS", "DA", "DE", "EL", "EN", "ES", "ET", "FI", "FR", "HU",
        "ID", "IT", "JA", "KO", "LT", "LV", "NB", "NL", "PL", "PT", "RO",
        "RU", "SK", "SL", "SV", "TR", "UK", "ZH",
    }
)

logger = logging.getLogger("whytranslate")
logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="DeepL Translate Service",
    version="0.2.0",
    docs_url="/docs" if ENABLE_DOCS else None,
    redoc_url="/redoc" if ENABLE_DOCS else None,
    openapi_url="/openapi.json" if ENABLE_DOCS else None,
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# --- Keamanan: rate limit per IP untuk POST /translate ---
RATE_LIMIT_REQUESTS = 30
RATE_LIMIT_WINDOW = 60  # detik


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Batasi jumlah terjemahan per IP agar kuota DeepL tidak habis disalahgunakan."""

    def __init__(self, app):
        super().__init__(app)
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    async def dispatch(self, request: Request, call_next):
        if request.method == "POST" and request.url.path == "/translate":
            ip = request.client.host if request.client else "unknown"
            now = time.monotonic()
            with self._lock:
                q = self._hits[ip]
                while q and now - q[0] > RATE_LIMIT_WINDOW:
                    q.popleft()
                if len(q) >= RATE_LIMIT_REQUESTS:
                    return JSONResponse(
                        status_code=429,
                        content={"detail": "Terlalu banyak permintaan, coba lagi dalam beberapa saat."},
                    )
                q.append(now)
        return await call_next(request)


# --- Keamanan: header HTTP standar ---
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self'; "
            "img-src 'self' data:; "
            "font-src 'self'; "
            "base-uri 'self'; "
            "form-action 'self'; "
            "frame-ancestors 'none'; "
            "object-src 'none'"
        )
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        return response


app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)


def _normalize_lang(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip().upper()
    return value or None


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_CHARS)
    source_lang: str | None = None
    target_lang: str = "EN"

    @field_validator("source_lang", "target_lang", mode="before")
    @classmethod
    def _upper_lang(cls, value):
        return _normalize_lang(value) if isinstance(value, str) else value

    @field_validator("target_lang")
    @classmethod
    def _target_supported(cls, value):
        if value not in SUPPORTED_LANGS:
            raise ValueError(f"target_lang tidak didukung: {value}")
        return value

    @field_validator("source_lang")
    @classmethod
    def _source_supported(cls, value):
        if value is not None and value not in SUPPORTED_LANGS:
            raise ValueError(f"source_lang tidak didukung: {value}")
        return value


def get_translator():
    if not API_KEY:
        raise HTTPException(
            status_code=503, detail="DEEPL_API_KEY belum diset di env container."
        )
    try:
        from deepl import DeepLClient
    except ImportError:
        raise HTTPException(status_code=500, detail="Library deepl tidak tersedia.")
    return DeepLClient(API_KEY, timeout_s=20)


@app.get("/")
def index():
    return FileResponse(TEMPLATES_DIR / "index.html")


@app.get("/health")
def health():
    # "ok" di sini artinya proses hidup, bukan DeepL-nya sehat.
    # deepl_configured=false menjelaskan kenapa /translate 503.
    return {"status": "ok", "deepl_configured": bool(API_KEY)}


@app.get("/usage")
def usage():
    translator = get_translator()
    try:
        u = translator.get_usage()
    except Exception:
        logger.exception("Gagal ambil usage")
        raise HTTPException(status_code=502, detail="Gagal mengambil data kuota.")
    char = getattr(u, "character", None)
    doc = getattr(u, "document", None)
    return {
        "character": {
            "used": char.count if char else None,
            "limit": char.limit if char else None,
        },
        "document": {
            "used": doc.count if doc else None,
            "limit": doc.limit if doc else None,
        },
    }


@app.post("/translate")
def translate(req: TranslateRequest):
    translator = get_translator()
    try:
        tr = translator.translate_text(
            req.text, source_lang=req.source_lang or None, target_lang=req.target_lang
        )
    except Exception as exc:
        # Jangan samakan semua kegagalan DeepL jadi satu pesan 502.
        # Pesan ke client dibedakan, detail asli cukup di log server
        # (tanpa API key) supaya user tahu harus apa: ganti key,
        # tunggu kuota, atau perbaiki bahasa.
        try:
            from deepl import (
                AuthorizationException,
                ConnectionException,
                DeepLException,
                QuotaExceededException,
                TooManyRequestsException,
            )
        except ImportError:
            raise HTTPException(
                status_code=502, detail="Terjemahan gagal, coba lagi nanti."
            )
        logger.exception("Terjemahan gagal: %s", type(exc).__name__)
        if isinstance(exc, AuthorizationException):
            raise HTTPException(
                status_code=502,
                detail="API key DeepL tidak valid. Periksa DEEPL_API_KEY.",
            )
        if isinstance(exc, QuotaExceededException):
            raise HTTPException(
                status_code=502,
                detail="Kuota DeepL habis untuk periode ini. Cek /usage atau tunggu periode berikutnya.",
            )
        if isinstance(exc, TooManyRequestsException):
            raise HTTPException(
                status_code=429,
                detail="DeepL membatasi permintaan. Tunggu sebentar lalu coba lagi.",
            )
        if isinstance(exc, ConnectionException):
            raise HTTPException(
                status_code=502,
                detail="Tidak bisa terhubung ke DeepL. Periksa koneksi lalu coba lagi.",
            )
        if isinstance(exc, DeepLException) and exc.http_status_code == 400:
            raise HTTPException(
                status_code=400,
                detail="Bahasa sumber atau target tidak didukung DeepL.",
            )
        raise HTTPException(
            status_code=502, detail="Terjemahan gagal, coba lagi nanti."
        )
    return {"translation": tr.text, "detected_lang": tr.detected_source_lang}
