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
from pydantic import BaseModel, Field
from starlette.middleware.base import BaseHTTPMiddleware

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

API_KEY = os.environ.get("DEEPL_API_KEY", "").strip()

logger = logging.getLogger("whytranslate")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="DeepL Translate Service", version="0.2.0")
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


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    source_lang: str | None = None
    target_lang: str = "en"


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
    return {"status": "ok"}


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
    except Exception:
        logger.exception("Terjemahan gagal")
        raise HTTPException(status_code=502, detail="Terjemahan gagal, coba lagi nanti.")
    return {"translation": tr.text, "detected_lang": tr.detected_source_lang}
