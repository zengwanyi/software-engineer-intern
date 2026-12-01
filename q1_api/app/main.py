"""Securities account identity verification: API entry point.

Keep the ASGI entry point importable as `app.main:app` from q1_api/.
Organize application modules within this package. The repository README
defines fixed paths and names in section 2.
"""
from fastapi import FastAPI
from .batches import router as batches_router
from .reviews import router as reviews_router
from .exports import router as exports_router

app = FastAPI(title="Securities Account Identity Verification")
app.include_router(batches_router)
app.include_router(reviews_router)
app.include_router(exports_router)

@app.get("/api/health")
def health():
    return {"status": "ok"}
