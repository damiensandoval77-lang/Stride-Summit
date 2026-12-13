-- Apply after secure_snapshots.sql to the dedicated Stride & Summit project.
-- A signed JWT alone can outlive logout. Sensitive backup access also requires
-- its server-side session to still exist. No client-selected user ID is trusted.
create schema if not exists stride_private;
revoke all on schema stride_private from public, anon;
grant usage on schema stride_private to authenticated;

create or replace function stride_private.current_session_active()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
 select auth.uid() is not null and exists (
  select 1 from auth.sessions as session
  where session.id = case
    when auth.jwt()->>'session_id' ~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
    then (auth.jwt()->>'session_id')::uuid else null end
    and session.user_id = auth.uid()
    and (session.not_after is null or session.not_after > now())
 );
$$;
revoke all on function stride_private.current_session_active() from public, anon;
grant execute on function stride_private.current_session_active() to authenticated;

-- This exposed wrapper has no elevated privileges. Its only result describes
-- the calling account's own session. The private helper cannot inspect others.
create or replace function public.stride_session_active()
returns boolean language sql stable security invoker set search_path = ''
as $$ select stride_private.current_session_active(); $$;
revoke all on function public.stride_session_active() from public, anon;
grant execute on function public.stride_session_active() to authenticated;

drop policy if exists own_read on public.stride_snapshots;
drop policy if exists own_insert on public.stride_snapshots;
drop policy if exists own_update on public.stride_snapshots;
drop policy if exists own_delete on public.stride_snapshots;
create policy own_read on public.stride_snapshots for select to authenticated
 using ((select auth.uid()) = user_id and (select stride_private.current_session_active()));
create policy own_insert on public.stride_snapshots for insert to authenticated
 with check ((select auth.uid()) = user_id and (select stride_private.current_session_active()));
create policy own_update on public.stride_snapshots for update to authenticated
 using ((select auth.uid()) = user_id and (select stride_private.current_session_active()))
 with check ((select auth.uid()) = user_id and (select stride_private.current_session_active()));
create policy own_delete on public.stride_snapshots for delete to authenticated
 using ((select auth.uid()) = user_id and (select stride_private.current_session_active()));
