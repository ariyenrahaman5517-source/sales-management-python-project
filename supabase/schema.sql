-- Store Management System - Supabase PostgreSQL Schema
-- Run this script in your Supabase project's SQL Editor.

create extension if not exists pgcrypto;

-- 1. Users table for login & registration
create table if not exists public.users (
    id uuid primary key default gen_random_uuid(),
    full_name text not null,
    email text not null unique,
    password_hash text not null,
    role text not null default 'staff',
    created_at timestamptz not null default now()
);

-- 2. Sales records table
create table if not exists public.sales_records (
    id bigint generated always as identity primary key,
    product_name text not null,
    category text not null default 'General',
    quantity integer not null check (quantity > 0),
    unit_price numeric(12, 2) not null check (unit_price >= 0),
    total_amount numeric(12, 2) generated always as (round((quantity * unit_price)::numeric, 2)) stored,
    customer_name text not null default 'Walk-in Customer',
    sale_date date not null default current_date,
    created_by text,
    created_at timestamptz not null default now()
);

create index if not exists idx_sales_records_sale_date
    on public.sales_records (sale_date desc);

create index if not exists idx_sales_records_product_name
    on public.sales_records (product_name);

-- 3. Optional initial sample sales records
insert into public.sales_records (product_name, category, quantity, unit_price, customer_name, sale_date, created_by)
values
    ('Wireless Barcode Scanner', 'Electronics', 6, 2499.00, 'Apex Retail Mart', '2026-12-01', 'admin@store.com'),
    ('Thermal Receipt Roll (Pack of 10)', 'Stationery', 18, 320.00, 'Green Basket Grocers', '2026-12-02', 'admin@store.com'),
    ('POS Cash Drawer', 'Hardware', 4, 3850.00, 'Metro Pharmacy', '2026-12-04', 'admin@store.com'),
    ('USB-C Billing Cable', 'Accessories', 3, 299.00, 'Walk-in Customer', '2026-12-06', 'admin@store.com'),
    ('Thermal Receipt Roll (Pack of 10)', 'Stationery', 12, 320.00, 'City Book House', '2026-12-08', 'admin@store.com')
on conflict do nothing;
