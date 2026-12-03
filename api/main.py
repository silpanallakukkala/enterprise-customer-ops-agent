from fastapi import FastAPI

from api.routes_admin import router as admin_router
from api.routes_chat import router as chat_router


app = FastAPI(
    title="Enterprise Customer Operations API",
    version="0.3.0",
)
app.include_router(chat_router)
app.include_router(admin_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
