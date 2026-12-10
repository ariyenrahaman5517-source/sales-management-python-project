-- Store Management System - Supabase PostgreSQL Schema
-- Safe to run in Supabase SQL Editor or via migrations.

create extension if not exists pgcrypto;

-- 1. Users table (for server-side service_role auth mode)
create table if not exists public.users (
    id uuid primary key default gen_random_uuid(),
    full_name text not null,
    email text not null unique,
    password_hash text not null,
    role text not null default 'staff',
    created_at timestamptz not null default now()
);

alter table public.users enable row level security;

-- 2. Sales records table
create table if not exists public.sales_records (
    id bigint generated always as identity primary key,
    user_id uuid references auth.users(id) on delete set null,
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

alter table public.sales_records enable row level security;

create index if not exists idx_sales_records_sale_date
    on public.sales_records (sale_date desc);

create index if not exists idx_sales_records_product_name
    on public.sales_records (product_name);

create index if not exists idx_sales_records_user_id
    on public.sales_records (user_id);

-- Row Level Security policies for authenticated Supabase Auth users
drop policy if exists "sales_records_select_own" on public.sales_records;
create policy "sales_records_select_own"
    on public.sales_records
    for select
    to authenticated
    using ((select auth.uid()) = user_id or user_id is null);

drop policy if exists "sales_records_insert_own" on public.sales_records;
create policy "sales_records_insert_own"
    on public.sales_records
    for insert
    to authenticated
    with check ((select auth.uid()) = user_id);

drop policy if exists "sales_records_update_own" on public.sales_records;
create policy "sales_records_update_own"
    on public.sales_records
    for update
    to authenticated
    using ((select auth.uid()) = user_id)
    with check ((select auth.uid()) = user_id);

drop policy if exists "sales_records_delete_own" on public.sales_records;
create policy "sales_records_delete_own"
    on public.sales_records
    for delete
    to authenticated
    using ((select auth.uid()) = user_id);

-- 3. Initial sample sales records (shared starter catalog rows with user_id IS NULL)
insert into public.sales_records (user_id, product_name, category, quantity, unit_price, customer_name, sale_date, created_by)
select null, v.product_name, v.category, v.quantity, v.unit_price, v.customer_name, v.sale_date::date, v.created_by
from (
    values
        ('Wireless Barcode Scanner', 'Electronics', 6, 2499.00, 'Apex Retail Mart', '2026-12-01', 'admin@store.com'),
        ('Thermal Receipt Roll (Pack of 10)', 'Stationery', 18, 320.00, 'Green Basket Grocers', '2026-12-02', 'admin@store.com'),
        ('POS Cash Drawer', 'Hardware', 4, 3850.00, 'Metro Pharmacy', '2026-12-04', 'admin@store.com'),
        ('USB-C Billing Cable', 'Accessories', 3, 299.00, 'Walk-in Customer', '2026-12-06', 'admin@store.com'),
        ('Thermal Receipt Roll (Pack of 10)', 'Stationery', 12, 320.00, 'City Book House', '2026-12-08', 'admin@store.com')
) as v(product_name, category, quantity, unit_price, customer_name, sale_date, created_by)
where not exists (select 1 from public.sales_records limit 1);
