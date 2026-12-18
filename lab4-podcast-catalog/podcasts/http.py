import json
import os
from pathlib import Path
from time import monotonic
from uuid import UUID

from fastapi import APIRouter
from psycopg.errors import OperationalError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from starlette.routing import Match

from .db import connect
from .models import Error, Result

PREFIX = "/api/v1"
CONTRACT = json.loads(Path(__file__).with_name("contract.json").read_text(encoding="utf-8"))
MESSAGES = {code: message for item in CONTRACT.values() for _, code, message in item["errors"]}
MESSAGES.update(
    VALIDATION_ERROR="Переданные данные не прошли проверку",
    UNAUTHORIZED="Необходимо войти в учётную запись",
    FORBIDDEN="Недостаточно прав для операции",
    INVALID_CREDENTIALS="Неверный email или пароль",
    TOO_MANY_REQUESTS="Слишком много запросов. Повторите позже",
    SERVICE_UNAVAILABLE="База данных временно недоступна",
)

router = APIRouter(prefix=PREFIX)
STAFF = ("OPERATOR", "ADMIN")


class APIError(Exception):
    def __init__(self, status, code, details=None):
        self.status = status
        self.code = code
        self.details = details or []

    def response(self, headers=None):
        return JSONResponse(self.status_body(), status_code=self.status, headers=headers)

    def status_body(self):
        return {"error": {"code": self.code, "message": MESSAGES[self.code], "details": self.details}}


def endpoint(method, path, model, status=200):
    meta = CONTRACT[f"{method} {path}"]
    access = meta["access"]
    responses = {}
    for http_status, code, description in [
        *meta["errors"],
        (429, "TOO_MANY_REQUESTS", "Превышен лимит запросов"),
        (503, "SERVICE_UNAVAILABLE", "База данных временно недоступна"),
    ]:
        response = responses.setdefault(int(http_status), {"model": Error, "description": ""})
        response["description"] += f"- `{code}` — {description}\n"
    responses[429]["headers"] = {
        "Retry-After": {"description": "Секунды до снятия ограничения", "schema": {"type": "integer"}}
    }
    guest = "Гость" in access
    guest_only = access == ["Гость"]
    parameters = [{
        "name": "X-User-Id",
        "in": "header",
        "required": not guest,
        "description": (
            "UUID вошедшей учётной записи. В гостевой операции передача UUID активной сессии запрещена."
            if guest_only else "UUID учётной записи с активным входом. Для просмотра от гостя заголовок опускается."
        ),
        "schema": {"type": "string", "format": "uuid"},
    }]

    def register(function):
        function.catalog_access = access
        router.add_api_route(
            path, function, methods=[method], response_model=Result[model],
            status_code=status, summary=meta["summary"], description=meta["description"],
            responses=responses, openapi_extra={"parameters": parameters},
            tags=["Учётные записи" if path.startswith(("/auth", "/account", "/users", "/operators"))
                  else "Подписки" if path.endswith("/subscription") or path == "/feed" else "Каталог"],
        )
        return function

    return register


def find_identity(header):
    try:
        account_id = UUID(header)
    except ValueError:
        return None
    with connect() as db:
        return db.execute(
            """SELECT id, role FROM accounts
               WHERE id = %s AND is_logged_in AND email_confirmed AND NOT is_blocked""",
            (account_id,),
        ).fetchone()


class AccessControlMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        for route in request.app.routes:
            if route.matches(request.scope)[0] is Match.FULL:
                access = getattr(route.endpoint, "catalog_access", None)
                break
        else:
            access = None
        if not access:
            return await call_next(request)

        header = request.headers.get("X-User-Id")
        try:
            account = await run_in_threadpool(find_identity, header) if header is not None else None
        except OperationalError:
            return APIError(503, "SERVICE_UNAVAILABLE").response()

        request.state.account = account
        if access == ["Гость"]:
            if account:
                return APIError(403, "ALREADY_AUTHENTICATED").response()
        elif account is None:
            if header is not None or "Гость" not in access:
                return APIError(401, "UNAUTHORIZED").response()
        elif {"USER": "Пользователь", "OPERATOR": "Оператор", "ADMIN": "Администратор"}[
            account["role"]
        ] not in access:
            return APIError(403, "FORBIDDEN").response()
        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.limit = int(os.getenv("RATE_LIMIT", "60"))
        self.seconds = int(os.getenv("RATE_WINDOW", "60"))
        if min(self.limit, self.seconds) < 1:
            raise ValueError("RATE_LIMIT и RATE_WINDOW должны быть положительными")
        self.clients = {}
        self.cleanup_at = 0.0

    async def dispatch(self, request, call_next):
        if request.url.path.startswith(PREFIX + "/"):
            now = monotonic()
            if now >= self.cleanup_at:
                self.clients = {ip: entry for ip, entry in self.clients.items() if entry[0] > now}
                self.cleanup_at = now + self.seconds

            ip = request.client.host if request.client else "local"
            deadline, count = self.clients.get(ip, (now, 0))
            if deadline <= now:
                deadline, count = now + self.seconds, 0
            if count >= self.limit:
                from math import ceil
                return APIError(429, "TOO_MANY_REQUESTS").response(
                    {"Retry-After": str(ceil(deadline - now))}
                )
            self.clients[ip] = (deadline, count + 1)
        return await call_next(request)
