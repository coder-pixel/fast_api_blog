from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from fast_api_blog.database import Base, engine
from fast_api_blog.routers import posts, users

# Base.metadata.create_all(bind=engine) # synchronous way to create our DB tables, if not existing otherwise ignored (idempotent)


# asynchronous way to create our DB tables, if not existing otherwise ignored (idempotent)
@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Shutdown
    await engine.dispose()


app = FastAPI(lifespan=lifespan)

# app.mount("/static", StaticFiles(directory="static"), name="static")
MEDIA_DIR = Path(__file__).resolve().parent / "media"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")

# -------------------------------------------------------------------- USER ROUTES ----------------------------------------------------------------
app.include_router(users.router, prefix="/api/users", tags=["Users"])

# -------------------------------------------------------------------- POSTS ROUTES ---------------------------------------------------------------
app.include_router(posts.router, prefix="/api/posts", tags=["Posts"])


# ------------------------------------------------------ General Exception Handlers routes --------------------------------------------------------
@app.exception_handler(StarletteHTTPException)
async def general_http_exception_handler(
    request: Request,
    exception: StarletteHTTPException,
):
    if request.url.path.startswith("/api"):
        return await http_exception_handler(request, exception)

    # message = (
    #     exception.detail
    #     if exception.detail
    #     else "An error occurred. Please check your request and try again."
    # )

    # return templates.TemplateResponse(
    #     request,
    #     "error.html",
    #     {
    #         "status_code": exception.status_code,
    #         "title": exception.status_code,
    #         "message": message,
    #     },
    #     status_code=exception.status_code,
    # )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exception: RequestValidationError
):
    if request.url.path.startswith("/api"):
        # return JSONResponse(
        #     status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        #     content={"detail": exception.errors()},
        # )
        return await request_validation_exception_handler(request, exception)

    # return templates.TemplateResponse(
    #     request,
    #     "error.html",
    #     {
    #         "status_code": status.HTTP_422_UNPROCESSABLE_CONTENT,
    #         "title": status.HTTP_422_UNPROCESSABLE_CONTENT,
    #         "message": "Invalid request. Please check your input and try again.",
    #     },
    #     status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    # )
