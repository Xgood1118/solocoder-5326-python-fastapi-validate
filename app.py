import os
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from routes import router
from i18n import parse_accept_language, get_message


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(
    title="Data Validation API",
    description="A powerful data validation service with nested validation, custom expressions, and i18n support.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.4f}"
    return response


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    accept_language = request.headers.get("accept-language", None)
    language = parse_accept_language(accept_language)

    errors = []
    for error in exc.errors():
        loc = error.get("loc", [])
        field_parts = []
        for part in loc:
            if isinstance(part, int):
                if field_parts:
                    field_parts[-1] = f"{field_parts[-1]}[{part}]"
                else:
                    field_parts.append(f"[{part}]")
            else:
                field_parts.append(str(part))
        field = ".".join(field_parts)

        msg = error.get("msg", "Validation error")
        type_ = error.get("type", "unknown")

        errors.append({
            "field": field,
            "code": f"request_{type_}",
            "message": msg,
            "rule": type_,
        })

    return JSONResponse(
        status_code=422,
        content={
            "detail": "Validation error",
            "errors": errors,
        },
    )


app.include_router(router, prefix="/api/v1")


@app.get("/")
async def root():
    return {
        "name": "Data Validation API",
        "version": "1.0.0",
        "docs": "/docs",
        "api_prefix": "/api/v1",
    }


def main():
    import uvicorn

    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))

    uvicorn.run(
        "app:app",
        host=host,
        port=port,
        reload=False,
        workers=1,
    )


if __name__ == "__main__":
    main()
