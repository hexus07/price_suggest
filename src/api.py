"""HTTP API for the price suggestion.

Run locally from the project root:  env/bin/uvicorn src.api:app --reload
Docs: http://127.0.0.1:8000/docs
"""
import os
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from src import suggest as s

app = FastAPI(title="Price suggestion API", version="1.0")

# the landing page lives on another domain (Vercel), so the browser needs CORS
origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5500,http://localhost:5500,http://localhost:8080").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["*"])


class SuggestRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=80, examples=["iPhone 13 128GB unlocked"])
    category: str = Field(..., examples=["Electronics > Cell phones & accessories > Cell phones & smartphones"])
    condition: Literal["New", "Like new", "Good", "Fair", "Poor"]
    brand: Optional[str] = Field(None, examples=["Apple"])


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/options")
def options():
    """Everything the form needs for its dropdowns."""
    return {"categories": s.CATEGORY_TREE, "brands": s.BRANDS, "conditions": list(s.COND_ID)}


@app.post("/suggest")
def suggest(req: SuggestRequest):
    try:
        return s.suggest(req.title, req.category, req.condition, req.brand)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
