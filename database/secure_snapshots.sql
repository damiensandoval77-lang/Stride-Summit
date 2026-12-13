-- Apply only to a dedicated Stride & Summit Supabase project.
create table if not exists public.stride_snapshots (
 user_id uuid primary key references auth.users(id) on delete cascade,
 revision integer not null check (revision > 0),
 envelope jsonb not null check (jsonb_typeof(envelope) = 'object' and envelope->>'format' = 'stride-summit-encrypted-v1' and envelope ?& array['salt','iv','ciphertext'] and octet_length(envelope::text) <= 8000000),
 updated_at timestamptz not null default now()
);
alter table public.stride_snapshots enable row level security;
revoke all on public.stride_snapshots from public, anon;
grant select, insert, update, delete on public.stride_snapshots to authenticated;
create policy own_read on public.stride_snapshots for select to authenticated using ((select auth.uid()) = user_id);
create policy own_insert on public.stride_snapshots for insert to authenticated with check ((select auth.uid()) = user_id);
create policy own_update on public.stride_snapshots for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy own_delete on public.stride_snapshots for delete to authenticated using ((select auth.uid()) = user_id);
