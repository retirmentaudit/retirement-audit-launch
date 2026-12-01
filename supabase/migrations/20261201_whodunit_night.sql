-- Whodunit Night kits and unlock gate. NOT APPLIED. Review, then run in the
-- Supabase SQL editor only after you approve it. Safe to run more than once.
-- Requires public.unlocks from 20261127_loan_plan_audit.sql and the revoke in
-- 20261128_loan_unlock_server_write.sql. Does not change user_profiles,
-- scenarios, loan_scenarios, dealer_fee_quotes, or those apps' unlock gates.

create table if not exists public.whodunit_kits (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  name text not null default 'My kit',
  inputs jsonb not null default '{}'::jsonb,
  kit jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  expires_at timestamptz not null default (now() + interval '30 days')
);

comment on table public.whodunit_kits is
  'Saved Whodunit Night inputs and kits for the signed-in host. Rows expire 30 days after they are saved.';

create index if not exists whodunit_kits_user_created_idx
  on public.whodunit_kits (user_id, created_at desc);

create index if not exists whodunit_kits_expires_idx
  on public.whodunit_kits (expires_at);

alter table public.whodunit_kits enable row level security;
alter table public.whodunit_kits force row level security;

drop policy if exists "Users read own whodunit kits" on public.whodunit_kits;
create policy "Users read own whodunit kits"
  on public.whodunit_kits for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users insert own whodunit kits" on public.whodunit_kits;
create policy "Users insert own whodunit kits"
  on public.whodunit_kits for insert to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users update own whodunit kits" on public.whodunit_kits;
create policy "Users update own whodunit kits"
  on public.whodunit_kits for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users delete own whodunit kits" on public.whodunit_kits;
create policy "Users delete own whodunit kits"
  on public.whodunit_kits for delete to authenticated
  using ((select auth.uid()) = user_id);

revoke all on table public.whodunit_kits from anon, public;
grant select, insert, update, delete on table public.whodunit_kits to authenticated;

-- The host cannot push an expiry past 30 days, and cannot keep a row alive by editing it.
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

create or replace function private.stamp_whodunit_expiry()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  if tg_op = 'INSERT' then
    new.created_at := now();
    new.expires_at := now() + interval '30 days';
  else
    new.expires_at := old.expires_at;
    new.created_at := old.created_at;
    new.user_id := old.user_id;
  end if;
  return new;
end;
$$;

drop trigger if exists whodunit_kits_stamp_expiry on public.whodunit_kits;
create trigger whodunit_kits_stamp_expiry
  before insert or update on public.whodunit_kits
  for each row execute function private.stamp_whodunit_expiry();

revoke all on function private.stamp_whodunit_expiry() from public, anon, authenticated;

-- Deletes every expired kit. Not granted to signed-in users.
-- Schedule it from the Supabase SQL editor if pg_cron is available:
--   select cron.schedule('whodunit-night-purge', '15 4 * * *',
--     'select public.delete_expired_whodunit_kits()');
-- The app also deletes the signed-in host's expired rows on sign-in.

create or replace function public.delete_expired_whodunit_kits()
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  removed integer;
begin
  delete from public.whodunit_kits where expires_at < now();
  get diagnostics removed = row_count;
  return removed;
end;
$$;

revoke all on function public.delete_expired_whodunit_kits() from public, anon, authenticated;

create or replace function public.delete_my_whodunit_kits()
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    raise exception 'login required' using errcode = '28000';
  end if;
  delete from public.whodunit_kits where user_id = auth.uid();
end;
$$;

revoke all on function public.delete_my_whodunit_kits() from public, anon;
grant execute on function public.delete_my_whodunit_kits() to authenticated;

-- Unlock gate. Its own token (Streamlit secret WHODUNIT_UNLOCK_RECORD_TOKEN),
-- stored here only as a SHA-256 digest. After applying, set it once in the SQL
-- editor (never commit the real value):
--
--   insert into private.whodunit_unlock_gate (id, token_sha256)
--   values (1, encode(extensions.digest(convert_to('PASTE_WHODUNIT_UNLOCK_RECORD_TOKEN', 'utf8'), 'sha256'), 'hex'))
--   on conflict (id) do update set token_sha256 = excluded.token_sha256;
--
-- A missing row fails closed: record_whodunit_unlock will not write.

create table if not exists private.whodunit_unlock_gate (
  id integer primary key default 1,
  token_sha256 text not null,
  constraint whodunit_unlock_gate_singleton check (id = 1)
);

revoke all on table private.whodunit_unlock_gate from public, anon, authenticated;

create extension if not exists pgcrypto with schema extensions;

create or replace function public.record_whodunit_unlock(p_session_id text, p_token text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  caller uuid;
  expected text;
  presented text;
begin
  caller := auth.uid();
  if caller is null then
    raise exception 'login required' using errcode = '28000';
  end if;

  if p_session_id is null or p_session_id !~ '^cs_[A-Za-z0-9_]+$' or char_length(p_session_id) < 8 then
    raise exception 'invalid session' using errcode = '22023';
  end if;
  if p_token is null or char_length(p_token) < 16 then
    raise exception 'not allowed' using errcode = '42501';
  end if;

  select token_sha256 into expected from private.whodunit_unlock_gate where id = 1;

  presented := encode(extensions.digest(convert_to(p_token, 'utf8'), 'sha256'), 'hex');
  if expected is null or presented is distinct from expected then
    raise exception 'not allowed' using errcode = '42501';
  end if;

  if exists (
    select 1 from public.unlocks
    where stripe_checkout_session_id = p_session_id
      and (user_id is distinct from caller or product <> 'whodunit_night')
  ) then
    raise exception 'session already used' using errcode = '23505';
  end if;

  if exists (
    select 1 from public.unlocks where user_id = caller and product = 'whodunit_night'
  ) then
    return;
  end if;

  insert into public.unlocks (
    user_id, product, stripe_checkout_session_id, paid_at, terms_accepted_at, amount_cents
  ) values (
    caller, 'whodunit_night', p_session_id, now(), now(), 1900
  );
end;
$$;

comment on function public.record_whodunit_unlock(text, text) is
  'Writes the signed-in user''s whodunit_night unlock after the app has checked the Checkout Session with Stripe. The token must match private.whodunit_unlock_gate.';

revoke all on function public.record_whodunit_unlock(text, text) from public, anon;
grant execute on function public.record_whodunit_unlock(text, text) to authenticated;
