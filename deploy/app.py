"""Single hosted service for the two independently runnable labs."""

from base64 import b64decode
from binascii import Error as Base64Error
from importlib import import_module
import os
from pathlib import Path
import secrets
import sys

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab4-podcast-catalog"))
catalog = import_module("lab4-podcast-catalog.main").app
matrix = import_module("lab3-matrix.main").app

password = os.environ.get("DEMO_PASSWORD", "")
if len(password) < 24:
    raise RuntimeError("Set DEMO_PASSWORD to a random password of at least 24 characters.")

expected = f"reviewer:{password}".encode()
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def demo_access(request: Request, call_next):
    if request.url.path == "/healthz":
        return await call_next(request)

    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    try:
        credentials = b64decode(token, validate=True) if scheme.lower() == "basic" else b""
    except (Base64Error, ValueError):
        credentials = b""
    if not secrets.compare_digest(credentials, expected):
        return PlainTextResponse(
            "Demo credentials required",
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="TRPO labs"', "Cache-Control": "no-store"},
        )
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


app.mount("/lab3", matrix)
app.mount("/", catalog)
