"""FastAPI backend entry point for Store Management System (Vercel + Local)."""

from __future__ import annotations

import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api.analytics import build_sales_analytics
from api.database import StoreDatabase

PROJECT_METADATA: dict[str, Any] = {
    "project_title": "Store Management System",
    "description": (
        "Store sales records, calculate total revenue, and identify highest "
        "and lowest sales and best-selling products using Python Lists and Dictionaries."
    ),
    "team_member": "Sheikh Ariyen Rahaman",
    "university_roll_number": "27632425018",
    "semester": "3",
    "academic_year": "2026-27",
    "guide": "Professor Nivedita Das",
    "hod": "Professor Arindam Ghosh",
}

app = FastAPI(
    title=PROJECT_METADATA["project_title"],
    description=PROJECT_METADATA["description"],
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_db() -> StoreDatabase:
    """Return a StoreDatabase instance configured from current environment."""
    return StoreDatabase()


# ----------------------------------------------------------------------
# Request schemas
# ----------------------------------------------------------------------
class SaleCreateRequest(BaseModel):
    product_name: str = Field(..., min_length=1, max_length=160)
    category: str = Field(default="General", max_length=80)
    quantity: int = Field(..., ge=1, le=100_000)
    unit_price: float = Field(..., ge=0.0, le=10_000_000.0)
    customer_name: str = Field(default="Walk-in Customer", max_length=120)
    sale_date: str | None = Field(default=None, max_length=20)


# ----------------------------------------------------------------------
# System & Metadata Routes
# ----------------------------------------------------------------------
@app.get("/api/health")
def health_check(db: StoreDatabase = Depends(get_db)) -> dict[str, Any]:
    """Report service health and active database mode."""
    return {
        "status": "ok",
        "storage_mode": db.mode,
        "supabase_configured": db.is_supabase_configured,
        "project_title": PROJECT_METADATA["project_title"],
    }


@app.get("/api/project-info")
def project_info() -> dict[str, Any]:
    """Return academic project metadata."""
    return PROJECT_METADATA


# ----------------------------------------------------------------------
# Sales & Analytics Routes
# ----------------------------------------------------------------------
@app.get("/api/sales")
def list_sales(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    db: StoreDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Return all stored sales records, optionally filtered."""
    try:
        records = db.list_sales(search=search, category=category)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"sales": records, "count": len(records), "storage_mode": db.mode}


@app.post("/api/sales", status_code=status.HTTP_201_CREATED)
def add_sale(
    payload: SaleCreateRequest,
    db: StoreDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Create a new sale record in Supabase or local fallback store."""
    sale_payload = {
        **payload.model_dump(),
        "created_by": "Store Dashboard",
    }

    try:
        record = db.create_sale(sale_payload)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"sale": record, "message": "Sale record stored successfully."}


@app.delete("/api/sales/{sale_id}")
def remove_sale(
    sale_id: int,
    db: StoreDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Delete a sale record by its numeric ID."""
    try:
        deleted = db.delete_sale(sale_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Sale record not found.")
    return {"deleted": True, "id": sale_id}


@app.get("/api/analytics")
def sales_analytics(
    db: StoreDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Compute total revenue, highest/lowest sales, and best-selling product."""
    try:
        records = db.list_sales()
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "analytics": build_sales_analytics(records),
        "storage_mode": db.mode,
    }


@app.get("/login")
@app.get("/login.html")
def redirect_legacy_login() -> RedirectResponse:
    """Redirect legacy login URLs directly to the main dashboard."""
    return RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)


# Serve documentation PDFs at /docs (local disk first, GitHub raw fallback on serverless)
DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"
GITHUB_DOCS_BASE = (
    "https://raw.githubusercontent.com/"
    "ariyenrahaman5517-source/sales-management-python-project/main/docs"
)
ALLOWED_DOC_PDFS = {
    "Store_Management_System_Mini_Project_Report.pdf",
    "Store_Management_System_Backend_Code.pdf",
}


@app.get("/docs/{filename}")
def get_doc_pdf(filename: str) -> Response:
    """Serve documentation PDFs inline from docs/ or GitHub raw fallback."""
    if filename not in ALLOWED_DOC_PDFS:
        raise HTTPException(status_code=404, detail="Document not found.")

    local_path = DOCS_DIR / filename
    headers = {"Content-Disposition": f'inline; filename="{filename}"'}
    if local_path.is_file():
        return FileResponse(path=local_path, media_type="application/pdf", headers=headers)

    req = urllib.request.Request(f"{GITHUB_DOCS_BASE}/{filename}", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            content = resp.read()
    except urllib.error.HTTPError as exc:
        raise HTTPException(status_code=404, detail="Document not found.") from exc
    except urllib.error.URLError as exc:
        raise HTTPException(status_code=502, detail="Unable to fetch document.") from exc

    return Response(
        content=content,
        media_type="application/pdf",
        headers={**headers, "Cache-Control": "public, max-age=3600"},
    )


# Serve static frontend locally when running `uvicorn api.index:app`
PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"
if PUBLIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(PUBLIC_DIR), html=True), name="public")
