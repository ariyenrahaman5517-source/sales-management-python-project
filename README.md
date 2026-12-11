# Store Management System

A full-stack **Store Management System** built with a **Python (FastAPI)** backend, **Supabase (PostgreSQL)** database, responsive **HTML/CSS/JS** dashboard frontend, and **Vercel** deployment.

## Live Links & Documentation

| Resource | Link |
| --- | --- |
| **Live Dashboard (Vercel)** | [https://sales-management-portal-six.vercel.app](https://sales-management-portal-six.vercel.app) |
| **Mini Project Report PDF (Vercel)** | [Store_Management_System_Mini_Project_Report.pdf](https://sales-management-portal-six.vercel.app/docs/Store_Management_System_Mini_Project_Report.pdf) ([repo copy](docs/Store_Management_System_Mini_Project_Report.pdf)) |
| **Backend Source Code PDF (Vercel)** | [Store_Management_System_Backend_Code.pdf](https://sales-management-portal-six.vercel.app/docs/Store_Management_System_Backend_Code.pdf) ([repo copy](docs/Store_Management_System_Backend_Code.pdf)) |

## Academic Project Details

- **Project Title:** Store Management System
- **Description:** Store sales records, calculate total revenue, and identify highest and lowest sales and best-selling products using Python **Lists** and **Dictionaries**.
- **Team Member:** Sheikh Ariyen Rahaman
- **University Roll Number:** 27632425018
- **Semester:** 3
- **Academic Year:** 2026-27
- **Guide:** Professor Nivedita Das
- **HOD:** Professor Arindam Ghosh

## Features

- **Direct Dashboard Access (`/`):** Opens directly into the Store Management System dashboard with no login barrier.
- **Python Lists & Dictionaries Analytics (`api/analytics.py`):**
  - Stores sales records as a Python `list[dict]`.
  - Computes **Total Revenue**, **Highest Sale**, **Lowest Sale**, and **Best-Selling Product** using Python dictionaries (`dict[str, dict]`) and list comprehensions/aggregations.
- **Supabase Database Integration (`api/database.py` & `supabase/schema.sql`):** Connects to Supabase via PostgREST using `SUPABASE_URL` and `SUPABASE_ANON_KEY` (or `SUPABASE_SERVICE_ROLE_KEY`), with automatic fallback to a seeded local JSON store (`/tmp/store_management_data.json`) when Supabase environment variables are not set.
- **Interactive Dashboard (`public/index.html`):** Add sales records, search/filter by product or category, view product performance bars, delete records, and export CSV.
- **Documentation & Reports (`docs/`):** Includes both the **Mini Project Report PDF** and **Backend Source Code PDF**, served directly under `/docs/` on Vercel.
- **Standalone Client-Side Dashboard (`standalone/Sales_Management_Dashboard.html`):** Self-contained offline HTML/JS dashboard backed by browser `localStorage`.

## Project Structure

```text
├── api/
│   ├── __init__.py
│   ├── analytics.py                               # Python Lists & Dictionaries sales analytics
│   ├── auth.py                                    # Optional password & token helpers
│   ├── database.py                                # Supabase REST & local JSON fallback
│   └── index.py                                   # FastAPI routes, /docs mount & static mount
├── docs/
│   ├── Store_Management_System_Backend_Code.pdf   # Backend source code documentation PDF
│   └── Store_Management_System_Mini_Project_Report.pdf  # Mini project report PDF
├── public/
│   ├── index.html                                 # Store Management Dashboard
│   ├── app.js                                     # Dashboard client logic
│   └── styles.css                                 # Responsive UI styling
├── standalone/
│   └── Sales_Management_Dashboard.html            # Standalone offline localStorage dashboard
├── supabase/
│   └── schema.sql                                 # PostgreSQL tables, RLS policies & seed rows
├── tests/
│   └── test_api.py                                # Automated pytest suite
├── .env.example
├── .gitignore
├── pyproject.toml
├── requirements.txt
└── vercel.json
```

## Setup & Deployment

### 1. Supabase Setup
1. Create a project in [Supabase](https://supabase.com/).
2. Open the **SQL Editor** and run [`supabase/schema.sql`](supabase/schema.sql).
3. Copy your **Project URL** and **Anon / Publishable Key** (or **Service Role Key**) from **Project Settings → API**.

### 2. Local Development
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Optional: add SUPABASE_URL & SUPABASE_ANON_KEY (or SUPABASE_SERVICE_ROLE_KEY)
uvicorn api.index:app --reload
```
Then open `http://127.0.0.1:8000/`.

### 3. Run Tests
```bash
pytest -q
```

### 4. Deploy to Vercel
1. Import this GitHub repository in [Vercel](https://vercel.com/) or deploy via Vercel CLI.
2. Add Environment Variables in Vercel Project Settings:
   - `SUPABASE_URL`
   - `SUPABASE_ANON_KEY` (or `SUPABASE_SERVICE_ROLE_KEY`)
3. Deploy — `vercel.json` routes `/api/*` and `/docs/*` through `api/index.py` and serves the dashboard from `public/`.
