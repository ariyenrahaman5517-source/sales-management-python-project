"""FastAPI backend entry point for Store Management System (Vercel + Local)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api.analytics import build_sales_analytics
from api.auth import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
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
    "guide": "Nivedita Das",
    "hod": "Arindam Ghosh",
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
class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=4, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=160)
    password: str = Field(..., min_length=1, max_length=128)


class SaleCreateRequest(BaseModel):
    product_name: str = Field(..., min_length=1, max_length=160)
    category: str = Field(default="General", max_length=80)
    quantity: int = Field(..., ge=1, le=100_000)
    unit_price: float = Field(..., ge=0.0, le=10_000_000.0)
    customer_name: str = Field(default="Walk-in Customer", max_length=120)
    sale_date: str | None = Field(default=None, max_length=20)


# ----------------------------------------------------------------------
# Auth dependency
# ----------------------------------------------------------------------
def get_current_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Validate Bearer token from Authorization header and return token claims."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    token = authorization.split(" ", 1)[1].strip()
    claims = decode_access_token(token)
    if not claims:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token. Please log in again.",
        )
    return claims


def _sanitize_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user.get("id"),
        "full_name": user.get("full_name"),
        "email": user.get("email"),
        "role": user.get("role", "staff"),
        "created_at": user.get("created_at"),
    }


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
# Authentication Routes
# ----------------------------------------------------------------------
@app.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: StoreDatabase = Depends(get_db)) -> dict[str, Any]:
    """Create a new store user account and issue a signed access token."""
    if "@" not in payload.email:
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")

    existing = db.get_user_by_email(payload.email)
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    try:
        user = db.create_user(
            full_name=payload.full_name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            role="staff",
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": _sanitize_user(user)}


@app.post("/api/auth/login")
def login(payload: LoginRequest, db: StoreDatabase = Depends(get_db)) -> dict[str, Any]:
    """Authenticate an existing user and return a signed access token."""
    try:
        user = db.get_user_by_email(payload.email)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    if not user or not verify_password(payload.password, str(user.get("password_hash", ""))):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": _sanitize_user(user)}


@app.get("/api/auth/me")
def me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Return the authenticated user's profile from the verified session token."""
    return {"user": current_user}


# ----------------------------------------------------------------------
# Sales & Analytics Routes
# ----------------------------------------------------------------------
@app.get("/api/sales")
def list_sales(
    search: str | None = Query(default=None),
    category: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(get_current_user),
    db: StoreDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Return all stored sales records plus computed analytics."""
    _ = current_user
    try:
        records = db.list_sales(search=search, category=category)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"sales": records, "count": len(records), "storage_mode": db.mode}


@app.post("/api/sales", status_code=status.HTTP_201_CREATED)
def add_sale(
    payload: SaleCreateRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: StoreDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Create a new sale record in Supabase or local fallback store."""
    try:
        record = db.create_sale(
            {
                **payload.model_dump(),
                "created_by": current_user.get("email"),
            }
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"sale": record, "message": "Sale record stored successfully."}


@app.delete("/api/sales/{sale_id}")
def remove_sale(
    sale_id: int,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: StoreDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Delete a sale record by its numeric ID."""
    _ = current_user
    try:
        deleted = db.delete_sale(sale_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Sale record not found.")
    return {"deleted": True, "id": sale_id}


@app.get("/api/analytics")
def sales_analytics(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: StoreDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Compute total revenue, highest/lowest sales, and best-selling product."""
    _ = current_user
    try:
        records = db.list_sales()
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "analytics": build_sales_analytics(records),
        "storage_mode": db.mode,
    }


# Serve static frontend locally when running `uvicorn api.index:app`
PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"
if PUBLIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(PUBLIC_DIR), html=True), name="public")
