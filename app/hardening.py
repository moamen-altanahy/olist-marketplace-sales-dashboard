"""Transport-level hardening for the sales API.

A request id on every answer, browser security headers with a content policy
for the page and a stricter one for the JSON, a small fixed-window limiter for
the one endpoint that writes, and ETag helpers so a repeat visit costs no work.
"""
import hashlib
import json
import logging
import re
import secrets
import threading
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

log = logging.getLogger("olist.http")

REQUEST_ID = "X-Request-ID"
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")

PAGE_CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "connect-src 'self'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"

UNSAFE = ("POST", "PUT", "PATCH", "DELETE")


def new_id():
    return secrets.token_hex(8)


class Limiter:
    """Fixed window per key, in memory: the function runs as one process."""

    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key, limit, window):
        now = time.monotonic()
        with self._lock:
            bucket = self._hits[key]
            while bucket and now - bucket[0] > window:
                bucket.popleft()
            if len(bucket) >= limit:
                return False, int(window - (now - bucket[0])) + 1
            bucket.append(now)
            return True, 0


limiter = Limiter()


def client_key(request):
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return getattr(request.client, "host", None) or "unknown"


class Hardening(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        incoming = request.headers.get(REQUEST_ID, "")
        request.state.request_id = incoming if _SAFE_ID.match(incoming) else new_id()
        request.state.started = time.perf_counter()
        if request.method in UNSAFE:
            site = (request.headers.get("sec-fetch-site") or "").lower()
            if site and site not in ("same-origin", "none"):
                return JSONResponse(
                    {"detail": "cross-site request refused", "code": "cross_site_request",
                     "request_id": request.state.request_id},
                    status_code=403,
                )
        try:
            response = await call_next(request)
        except Exception:  # an unexpected failure still answers with its id
            log.exception("unhandled error request_id=%s path=%s",
                          request.state.request_id, request.url.path)
            response = JSONResponse(
                {
                    "detail": "server error; reference %s" % request.state.request_id,
                    "code": "server_error",
                    "request_id": request.state.request_id,
                },
                status_code=500,
            )
        response.headers.setdefault(REQUEST_ID, request.state.request_id)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        # Any answer that is a document gets the page policy. Keying on a short path list meant /demo
        # and /status got the JSON policy, whose default-src 'none' blocks their own inline scripts.
        content_type = str(response.headers.get("content-type", ""))
        page = content_type.startswith("text/html") or request.url.path in ("/", "/docs", "/openapi.json")
        response.headers.setdefault("Content-Security-Policy", PAGE_CSP if page else API_CSP)
        if request.url.path.startswith("/api/") and request.method == "GET":
            response.headers.setdefault("Cache-Control", "public, max-age=60, stale-while-revalidate=300")
        else:
            response.headers.setdefault("Cache-Control", "no-store")
        return response


def etag_of(payload):
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(body).hexdigest()[:32]


def cached_json(request, payload, max_age=60):
    """Answer with an ETag and a 304 when the caller already has this body."""
    tag = etag_of(payload)
    sent = request.headers.get("if-none-match", "")
    seen = [part.strip().strip('"') for part in sent.split(",") if part.strip()]
    if tag in seen:
        response = Response(status_code=304)
    else:
        response = JSONResponse(payload)
    response.headers["ETag"] = '"%s"' % tag
    response.headers["Cache-Control"] = "public, max-age=%d, stale-while-revalidate=300" % max_age
    return response
