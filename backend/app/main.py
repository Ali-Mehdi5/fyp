from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.routes import health, projects, requirements, generate, execute, workspace_gen, auth_projects, github_push, forgot_password

app = FastAPI(
    title=settings.APP_NAME,
    description="AI-Powered Software Project Management & Code Intelligence Platform Backend",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

cors_origins = [
    str(origin).rstrip("/")
    for origin in settings.BACKEND_CORS_ORIGINS
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(execute.router, prefix="/api/v1", tags=["Execution"])
app.include_router(workspace_gen.router, prefix="/api/v1", tags=["Workspace Generator"])
app.include_router(auth_projects.router, prefix="/api/v1")
app.include_router(health.router, prefix=settings.API_V1_STR)
app.include_router(projects.router, prefix=settings.API_V1_STR)
app.include_router(requirements.router, prefix=settings.API_V1_STR)
app.include_router(generate.router, prefix=settings.API_V1_STR)
app.include_router(github_push.router, prefix="/api/v1")
app.include_router(forgot_password.router, prefix="/api/v1")

@app.get("/")
def root():
    return {
        "message": f"Welcome to {settings.APP_NAME} API",
        "documentation": "/docs",
        "health_check": f"{settings.API_V1_STR}/health"
    }

@app.api_route("/ping", methods=["GET", "HEAD"])
def ping():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        ws_ping_interval=60,
        ws_ping_timeout=120,
    )