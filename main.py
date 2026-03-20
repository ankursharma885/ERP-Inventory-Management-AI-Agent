from fastapi import FastAPI
from contextlib import asynccontextmanager
from .db.database import init_db

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize DB on startup
    init_db()
    print("Database initialized.")
    yield
    # Shutdown logic if any
    print("Shutting down.")

app = FastAPI(
    title="AI Supply Chain Intelligence Engine (SCIE)",
    description="Autonomous decision-making engine for predictive procurement and risk simulation.",
    lifespan=lifespan
)

@app.get("/")
def read_root():
    return {"message": "Welcome to SCIE - AI Supply Chain Intelligence Engine"}

from app.routers import bom, procurement, risk

app.include_router(bom.router)
app.include_router(procurement.router)
app.include_router(risk.router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
