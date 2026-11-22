# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware
# from app.core.config import settings
# from app.api.routes import health, projects, requirements, generate

# app = FastAPI(
#     title=settings.APP_NAME,
#     description="AI-Powered Software Project Management & Code Intelligence Platform Backend",
#     version="1.0.0",
#     docs_url="/docs",
#     redoc_url="/redoc",
# )

# if settings.BACKEND_CORS_ORIGINS:
#     app.add_middleware(
#         CORSMiddleware,
#         allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
#         allow_credentials=True,
#         allow_methods=["*"],
#         allow_headers=["*"],
#     )

# app.include_router(health.router, prefix=settings.API_V1_STR)
# app.include_router(projects.router, prefix=settings.API_V1_STR)
# app.include_router(requirements.router, prefix=settings.API_V1_STR)
# app.include_router(generate.router, prefix=settings.API_V1_STR)


# @app.get("/")
# def root():
#     return {
#         "message": f"Welcome to {settings.APP_NAME} API",
#         "documentation": "/docs",
#         "health_check": f"{settings.API_V1_STR}/health"
#     }


# if __name__ == "__main__":
#     import uvicorn
#     uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)


from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.routes import health, projects, requirements, generate
from app.api.routes import execute
from app.api.routes import workspace_gen




app = FastAPI(
    title=settings.APP_NAME,
    description="AI-Powered Software Project Management & Code Intelligence Platform Backend",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)


# Jahan baaki routers include kiye hain wahan yeh line add karein:
app.include_router(execute.router, prefix="/api/v1", tags=["Execution"])
app.include_router(workspace_gen.router, prefix="/api/v1", tags=["Workspace Generator"])


# Explicitly allow React Frontend origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "*"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix=settings.API_V1_STR)
app.include_router(projects.router, prefix=settings.API_V1_STR)
app.include_router(requirements.router, prefix=settings.API_V1_STR)
app.include_router(generate.router, prefix=settings.API_V1_STR)


@app.get("/")
def root():
    return {
        "message": f"Welcome to {settings.APP_NAME} API",
        "documentation": "/docs",
        "health_check": f"{settings.API_V1_STR}/health"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)