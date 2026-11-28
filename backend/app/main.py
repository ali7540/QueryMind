from fastapi import FastAPI

app = FastAPI(title="QueryMind API", version="0.1.0")


@app.get("/")
async def root() -> dict[str, str]:
    """Placeholder root endpoint."""
    return {"status": "ok", "service": "querymind-backend"}
