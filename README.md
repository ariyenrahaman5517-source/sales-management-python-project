# Store Management System

A full-stack **Store Management System** built with a **Python (FastAPI)** backend, **Supabase (PostgreSQL)** database, modern responsive **HTML/CSS/JS** frontend with **Login/Authentication**, and **Vercel** deployment configuration.

## Academic Project Details

- **Project Title:** Store Management System
- **Description:** Store sales records, calculate total revenue, and identify highest and lowest sales and best-selling products using Python **Lists** and **Dictionaries**.
- **Team Member:** Sheikh Ariyen Rahaman
- **University Roll Number:** 27632425018
- **Semester:** 3
- **Academic Year:** 2026-27
- **Guide:** Nivedita Das
- **HOD:** Arindam Ghosh

## Features

- **Authentication & Login Page (`/login.html`):** Sign In and Create Account flows with PBKDF2-SHA256 password hashing and HMAC-SHA256 signed tokens. Includes a one-click demo account (`admin@store.com` / `Store@123`) when running in local fallback mode.
- **Python Lists & Dictionaries Analytics (`api/analytics.py`):**
  - Stores sales records as a Python `list[dict]`.
  - Computes **Total Revenue**, **Highest Sale**, **Lowest Sale**, and **Best-Selling Product** using Python dictionaries (`dict[str, dict]`) and list comprehensions/aggregations.
- **Supabase Database Integration (`api/database.py` & `supabase/schema.sql`):** Connects to Supabase via PostgREST using `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`. Automatically falls back to a seeded local JSON store (`/tmp/store_management_data.json`) when Supabase environment variables are not set.
- **Interactive Dashboard (`public/index.html`):** Add sales records, search/filter by product or category, view product performance bars, delete records, and export CSV.
- **Backend Code PDF (`docs/Store_Management_System_Backend_Code.pdf`):** Printable PDF containing project details and complete Python backend source code.

## Project Structure

```text
├── api/
│   ├── __init__.py
│   ├── analytics.py      # Python Lists & Dictionaries sales analytics
│   ├── auth.py           # Password hashing & signed token helpers
│   ├── database.py       # Supabase REST + local JSON fallback
│   └── index.py          # FastAPI routes & static mount
├── public/
│   ├── index.html        # Store Management Dashboard
│   ├── login.html        # Login & Registration page
│   ├── app.js            # Dashboard client logic
│   ├── auth.js           # Login/Register client logic
│   └── styles.css        # Responsive UI styling
├── supabase/
│   └── schema.sql        # PostgreSQL tables + sample seed rows
├── docs/
│   └── Store_Management_System_Backend_Code.pdf
├── tests/
│   └── test_api.py
├── .env.example
├── requirements.txt
└── vercel.json
```

## Setup & Deployment

### 1. Supabase Setup
1. Create a project in [Supabase](https://supabase.com/).
2. Open the **SQL Editor** and run [`supabase/schema.sql`](supabase/schema.sql).
3. Copy your **Project URL** and **service_role key** (from Project Settings → API).

### 2. Local Development
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Optional: add SUPABASE_URL & SUPABASE_SERVICE_ROLE_KEY
uvicorn api.index:app --reload
```
Then open `http://127.0.0.1:8000/login.html`.

### 3. Deploy to Vercel
1. Import this GitHub repository in [Vercel](https://vercel.com/).
2. Add Environment Variables in Vercel Project Settings:
   - `SUPABASE_URL`
   - `SUPABASE_SERVICE_ROLE_KEY`
   - `AUTH_SECRET`
3. Deploy — `vercel.json` routes `/api/*` to the Python FastAPI serverless function (`api/index.py`) and serves static pages from `public/`.
