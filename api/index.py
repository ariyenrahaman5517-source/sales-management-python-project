"""FastAPI backend entry point for Store Management System (Vercel + Local)."""

from __future__ import annotations

import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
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


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=4, max_length=160)
    redirect_to: str | None = Field(default=None, max_length=300)


class ResetPasswordRequest(BaseModel):
    access_token: str = Field(..., min_length=10, max_length=4096)
    new_password: str = Field(..., min_length=6, max_length=128)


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
def get_current_user(
    authorization: str | None = Header(default=None),
    db: StoreDatabase = Depends(get_db),
) -> dict[str, Any]:
    """Validate Bearer token from Authorization header and return user claims."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please log in.",
        )
    token = authorization.split(" ", 1)[1].strip()

    if db.uses_supabase_auth:
        sb_user = db.supabase_auth_get_user(token)
        if not sb_user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Supabase session. Please log in again.",
            )
        meta = sb_user.get("user_metadata") or {}
        return {
            "sub": sb_user.get("id"),
            "email": sb_user.get("email"),
            "full_name": meta.get("full_name") or sb_user.get("email"),
            "role": sb_user.get("role", "authenticated"),
            "access_token": token,
        }

    claims = decode_access_token(token)
    if not claims:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token. Please log in again.",
        )
    return {**claims, "access_token": token}


def _sanitize_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user.get("id"),
        "full_name": user.get("full_name"),
        "email": user.get("email"),
        "role": user.get("role", "staff"),
        "created_at": user.get("created_at"),
    }


def _format_supabase_auth_user(sb_user: dict[str, Any]) -> dict[str, Any]:
    meta = sb_user.get("user_metadata") or {}
    return {
        "id": sb_user.get("id"),
        "full_name": meta.get("full_name") or sb_user.get("email"),
        "email": sb_user.get("email"),
        "role": sb_user.get("role", "authenticated"),
        "created_at": sb_user.get("created_at"),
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
    """Create a new store user account and issue an access token."""
    if "@" not in payload.email:
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")

    if db.uses_supabase_auth:
        try:
            res = db.supabase_auth_signup(
                full_name=payload.full_name,
                email=payload.email,
                password=payload.password,
            )
        except RuntimeError as exc:
            message = str(exc)
            code = 409 if "already registered" in message.lower() else 400
            raise HTTPException(status_code=code, detail=message) from exc

        access_token = res.get("access_token")
        user_obj = res.get("user") or res
        identities = user_obj.get("identities") if isinstance(user_obj, dict) else None
        if not access_token:
            if isinstance(identities, list) and len(identities) == 0:
                raise HTTPException(
                    status_code=409,
                    detail="An account with this email already exists. Please sign in or click Forgot password to reset it.",
                )
            return {
                "pending_confirmation": True,
                "message": "Account created! Please check your email inbox to confirm your email, then sign in.",
                "user": _format_supabase_auth_user(user_obj),
            }
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user": _format_supabase_auth_user(user_obj),
        }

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
    """Authenticate an existing user and return an access token."""
    if db.uses_supabase_auth:
        try:
            res = db.supabase_auth_login(email=payload.email, password=payload.password)
        except RuntimeError as exc:
            message = str(exc)
            if "invalid login credentials" in message.lower():
                message = (
                    "Invalid email or password. If you haven't registered in Supabase yet, "
                    "switch to Create Account first (and confirm your email if prompted)."
                )
            elif "email not confirmed" in message.lower():
                message = (
                    "Email not confirmed yet. Please click the confirmation link in your "
                    "inbox (or disable Confirm email in Supabase Authentication settings)."
                )
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=message) from exc

        return {
            "access_token": res.get("access_token"),
            "token_type": "bearer",
            "user": _format_supabase_auth_user(res.get("user") or {}),
        }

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


@app.post("/api/auth/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest, db: StoreDatabase = Depends(get_db)
) -> dict[str, Any]:
    """Request a password reset email when Supabase Auth is active."""
    if "@" not in payload.email:
        raise HTTPException(status_code=400, detail="Please provide a valid email address.")
    if not db.uses_supabase_auth:
        raise HTTPException(
            status_code=400,
            detail="Password reset email is only available when Supabase Auth is active.",
        )
    try:
        db.supabase_auth_recover(payload.email, redirect_to=payload.redirect_to)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "message": "Password reset email sent! Check your inbox (and spam folder) for the recovery link."
    }


@app.post("/api/auth/reset-password")
def reset_password(
    payload: ResetPasswordRequest, db: StoreDatabase = Depends(get_db)
) -> dict[str, Any]:
    """Complete a Supabase Auth password reset using the recovery access token."""
    if not db.uses_supabase_auth:
        raise HTTPException(
            status_code=400,
            detail="Password reset is only available when Supabase Auth is active.",
        )
    try:
        db.supabase_auth_update_password(payload.access_token, payload.new_password)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"message": "Password updated successfully! You can now sign in with your new password."}


@app.get("/api/auth/me")
def me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    """Return the authenticated user's profile from the verified session token."""
    safe_user = {k: v for k, v in current_user.items() if k != "access_token"}
    return {"user": safe_user}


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
    try:
        records = db.list_sales(
            search=search,
            category=category,
            user_token=current_user.get("access_token"),
        )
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
    sale_payload = {
        **payload.model_dump(),
        "created_by": current_user.get("email"),
    }
    if db.uses_supabase_auth and current_user.get("sub"):
        sale_payload["user_id"] = current_user["sub"]

    try:
        record = db.create_sale(
            sale_payload,
            user_token=current_user.get("access_token"),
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
    try:
        deleted = db.delete_sale(
            sale_id,
            user_token=current_user.get("access_token"),
        )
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
    try:
        records = db.list_sales(user_token=current_user.get("access_token"))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "analytics": build_sales_analytics(records),
        "storage_mode": db.mode,
    }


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
