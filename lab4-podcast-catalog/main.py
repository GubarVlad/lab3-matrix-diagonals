from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from psycopg.errors import OperationalError
from starlette.exceptions import HTTPException

from podcasts import accounts, catalog  # Регистрируют маршруты в общем роутере.
from podcasts.http import APIError, AccessControlMiddleware, RateLimitMiddleware, router

app = FastAPI(
    title="Каталог подкастов",
    version="1.0.0",
    description="Сервер лабораторной работы № 4 по ТЗ «20-1».",
)
app.include_router(router)
app.add_middleware(AccessControlMiddleware)
app.add_middleware(RateLimitMiddleware)


@app.get("/", include_in_schema=False)
def homepage():
    return RedirectResponse("/docs")


@app.exception_handler(APIError)
async def api_error(request: Request, error: APIError):
    return error.response()


@app.exception_handler(OperationalError)
async def database_error(request: Request, error: OperationalError):
    return APIError(503, "SERVICE_UNAVAILABLE").response()


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError):
    details = [
        {"field": ".".join(map(str, item["loc"][1:])) or item["loc"][0], "message": item["msg"]}
        for item in error.errors()
    ]
    return APIError(400, "VALIDATION_ERROR", details).response()


@app.exception_handler(HTTPException)
async def http_error(request: Request, error: HTTPException):
    from fastapi.responses import JSONResponse
    return JSONResponse(
        {"error": {"code": f"HTTP_{error.status_code}", "message": error.detail, "details": []}},
        status_code=error.status_code,
        headers=error.headers,
    )


def openapi():
    from fastapi.openapi.utils import get_openapi
    if app.openapi_schema is None:
        schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes)
        for path in schema["paths"].values():
            for operation in path.values():
                responses = operation["responses"]
                if responses.pop("422", None) and "400" not in responses:
                    responses["400"] = {
                        "description": "VALIDATION_ERROR",
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Error"}}},
                    }
        schema.get("components", {}).get("schemas", {}).pop("HTTPValidationError", None)
        schema.get("components", {}).get("schemas", {}).pop("ValidationError", None)
        app.openapi_schema = schema
    return app.openapi_schema


app.openapi = openapi
