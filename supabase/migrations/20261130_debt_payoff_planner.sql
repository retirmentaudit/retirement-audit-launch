-- Debt Payoff Planner tables and unlock gate. NOT APPLIED. Review, then run in the
-- Supabase SQL editor only after Jacob approves launch. Safe to run more than once.
-- Requires public.unlocks from 20261127_loan_plan_audit.sql.
-- Does not change user_profiles, scenarios, loan_scenarios, dealer_fee_quotes,
-- record_loan_unlock, record_dealer_fee_unlock, private.loan_unlock_gate,
-- or private.dealer_fee_unlock_gate.

create table if not exists public.payoff_plans (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  name text not null default 'My payoff plan',
  inputs jsonb not null default '{}'::jsonb,
  summary jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table public.payoff_plans is
  'Saved Debt Payoff Planner inputs for the signed-in user. Results are recomputed when a row is opened.';

create index if not exists payoff_plans_user_created_idx
  on public.payoff_plans (user_id, created_at desc);

alter table public.payoff_plans enable row level security;
alter table public.payoff_plans force row level security;

drop policy if exists "Users read own payoff plans" on public.payoff_plans;
create policy "Users read own payoff plans"
  on public.payoff_plans for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users insert own payoff plans" on public.payoff_plans;
create policy "Users insert own payoff plans"
  on public.payoff_plans for insert to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users update own payoff plans" on public.payoff_plans;
create policy "Users update own payoff plans"
  on public.payoff_plans for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users delete own payoff plans" on public.payoff_plans;
create policy "Users delete own payoff plans"
  on public.payoff_plans for delete to authenticated
  using ((select auth.uid()) = user_id);

revoke all on table public.payoff_plans from anon;
grant select, insert, update, delete on table public.payoff_plans to authenticated;

-- Unlock gate. Its own token (Streamlit secret PAYOFF_UNLOCK_RECORD_TOKEN),
-- stored here only as a SHA-256 digest. After applying, set it once in the SQL
-- editor (never commit the real value):
--
--   insert into private.debt_payoff_unlock_gate (id, token_sha256)
--   values (1, encode(extensions.digest(convert_to('PASTE_PAYOFF_UNLOCK_RECORD_TOKEN', 'utf8'), 'sha256'), 'hex'))
--   on conflict (id) do update set token_sha256 = excluded.token_sha256;
--
-- A missing row fails closed: record_debt_payoff_unlock will not write.

create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

create table if not exists private.debt_payoff_unlock_gate (
  id integer primary key default 1,
  token_sha256 text not null,
  constraint debt_payoff_unlock_gate_singleton check (id = 1)
);

revoke all on table private.debt_payoff_unlock_gate from public, anon, authenticated;

create extension if not exists pgcrypto with schema extensions;

create or replace function public.record_debt_payoff_unlock(p_session_id text, p_token text)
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

  select token_sha256 into expected from private.debt_payoff_unlock_gate where id = 1;

  presented := encode(extensions.digest(convert_to(p_token, 'utf8'), 'sha256'), 'hex');
  if expected is null or presented is distinct from expected then
    raise exception 'not allowed' using errcode = '42501';
  end if;

  if exists (
    select 1 from public.unlocks
    where stripe_checkout_session_id = p_session_id
      and (user_id is distinct from caller or product <> 'debt_payoff_planner')
  ) then
    raise exception 'session already used' using errcode = '23505';
  end if;

  if exists (
    select 1 from public.unlocks where user_id = caller and product = 'debt_payoff_planner'
  ) then
    return;
  end if;

  insert into public.unlocks (
    user_id, product, stripe_checkout_session_id, paid_at, terms_accepted_at, amount_cents
  ) values (
    caller, 'debt_payoff_planner', p_session_id, now(), now(), 1200
  );
end;
$$;

comment on function public.record_debt_payoff_unlock(text, text) is
  'Writes the signed-in user''s debt_payoff_planner unlock after the app has checked the Checkout Session with Stripe. The token must match private.debt_payoff_unlock_gate.';

revoke all on function public.record_debt_payoff_unlock(text, text) from public, anon;
grant execute on function public.record_debt_payoff_unlock(text, text) to authenticated;

create or replace function public.delete_my_debt_payoff_unlock()
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    raise exception 'login required' using errcode = '28000';
  end if;
  delete from public.unlocks where user_id = auth.uid() and product = 'debt_payoff_planner';
end;
$$;

comment on function public.delete_my_debt_payoff_unlock() is
  'Deletes only the caller''s debt_payoff_planner unlock row. It cannot insert one.';

revoke all on function public.delete_my_debt_payoff_unlock() from public, anon;
grant execute on function public.delete_my_debt_payoff_unlock() to authenticated;
