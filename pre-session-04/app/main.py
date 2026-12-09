from fastapi import FastAPI

from app.routers.estimations import router

app = FastAPI(
    title="Estimador de software",
    description="Genera estimaciones con parámetros tipados y prompts versionados.",
)
app.include_router(router)


@app.get("/health", tags=["Servicio"])
async def health() -> dict[str, str]:
    return {"status": "ok"}

