from fastapi import FastAPI

from app.routers.estimations import router

app = FastAPI(
    title="Estimador CAG",
    description="Genera estimaciones de software con OpenAI y ejemplos históricos estáticos.",
)
app.include_router(router, prefix="/api/v1")


@app.get("/health", tags=["Servicio"])
async def health() -> dict[str, str]:
    return {"status": "ok"}

