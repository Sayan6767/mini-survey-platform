from fastapi import FastAPI

from app.routers import auth, public, results, surveys

app = FastAPI(title="Mini Survey Platform", version="1.0.0")

app.include_router(auth.router)
app.include_router(surveys.router)
app.include_router(results.router)
app.include_router(public.router)


@app.get("/health", tags=["service"])
def health():
    return {"status": "ok"}
