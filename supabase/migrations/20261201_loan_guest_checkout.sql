-- Guest checkout for Student Loan Plan Picker.
-- Run this in the Supabase SQL editor. It is safe to run more than once.
-- It does not change public.unlocks, public.loan_scenarios, public.user_profiles,
-- or public.scenarios. Retirement Audit and Dealer Fee Check are unchanged.
-- It does not create a Stripe product or price.
--
-- The app must retrieve the Checkout Session from Stripe and accept it
-- only when Stripe reports the payment as paid, before it calls
-- claim_loan_guest_purchase. This file has no argument for that status.
-- The recording token is the same UNLOCK_RECORD_TOKEN already stored as a
-- SHA-256 digest in private.loan_unlock_gate. No new secret.

create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

create extension if not exists pgcrypto with schema extensions;

create table if not exists public.loan_guest_purchases (
  id uuid primary key default gen_random_uuid(),
  scenario jsonb not null,
  scenario_sha256 text not null,
  stripe_checkout_session_id text unique,
  email text,
  status text not null default 'pending',
  created_at timestamptz not null default now(),
  paid_at timestamptz,
  constraint loan_guest_purchases_status check (status in ('pending', 'paid')),
  constraint loan_guest_purchases_sha check (char_length(scenario_sha256) = 64)
);

create index if not exists loan_guest_purchases_email_paid
  on public.loan_guest_purchases (email)
  where status = 'paid';

alter table public.loan_guest_purchases enable row level security;
revoke all on table public.loan_guest_purchases from public, anon, authenticated;

create or replace function public.prepare_loan_guest_purchase(
  p_scenario jsonb,
  p_sha256 text,
  p_token text
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  expected text;
  presented text;
  new_id uuid;
begin
  if p_token is null or char_length(p_token) < 16 then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  if p_sha256 is null or char_length(p_sha256) <> 64 then
    raise exception 'invalid scenario' using errcode = '22023';
  end if;
  if p_scenario is null or jsonb_typeof(p_scenario) <> 'object' then
    raise exception 'invalid scenario' using errcode = '22023';
  end if;

  select token_sha256 into expected
  from private.loan_unlock_gate
  where id = 1;

  presented := encode(extensions.digest(convert_to(p_token, 'utf8'), 'sha256'), 'hex');
  if expected is null or presented is distinct from expected then
    raise exception 'not allowed' using errcode = '42501';
  end if;

  insert into public.loan_guest_purchases (scenario, scenario_sha256, status)
  values (p_scenario, p_sha256, 'pending')
  returning id into new_id;
  return new_id;
end;
$$;

comment on function public.prepare_loan_guest_purchase(jsonb, text, text) is
  'Stores one unpaid scenario for a guest Checkout. The token must match private.loan_unlock_gate. It does not mark anything paid.';

revoke all on function public.prepare_loan_guest_purchase(jsonb, text, text) from public;
grant execute on function public.prepare_loan_guest_purchase(jsonb, text, text) to anon, authenticated;

create or replace function public.claim_loan_guest_purchase(
  p_purchase_id uuid,
  p_session_id text,
  p_email text,
  p_sha256 text,
  p_token text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  expected text;
  presented text;
  row public.loan_guest_purchases%rowtype;
  normalized text;
begin
  if p_token is null or char_length(p_token) < 16 then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  if p_session_id is null or p_session_id !~ '^cs_[A-Za-z0-9_]+$' or char_length(p_session_id) < 8 then
    raise exception 'invalid session' using errcode = '22023';
  end if;
  normalized := lower(btrim(coalesce(p_email, '')));
  if normalized = '' or position('@' in normalized) = 0 then
    raise exception 'missing email' using errcode = '22023';
  end if;

  select token_sha256 into expected
  from private.loan_unlock_gate
  where id = 1;
  presented := encode(extensions.digest(convert_to(p_token, 'utf8'), 'sha256'), 'hex');
  if expected is null or presented is distinct from expected then
    raise exception 'not allowed' using errcode = '42501';
  end if;

  select * into row
  from public.loan_guest_purchases
  where id = p_purchase_id
  for update;

  if row.id is null then
    raise exception 'missing purchase' using errcode = '02000';
  end if;
  if row.scenario_sha256 is distinct from p_sha256 then
    raise exception 'scenario mismatch' using errcode = '22023';
  end if;
  if exists (
    select 1
    from public.loan_guest_purchases other
    where other.stripe_checkout_session_id = p_session_id
      and other.id is distinct from row.id
  ) then
    raise exception 'session already used' using errcode = '23505';
  end if;
  if row.status = 'paid' then
    if row.stripe_checkout_session_id is distinct from p_session_id then
      raise exception 'session already used' using errcode = '23505';
    end if;
    return row.scenario;
  end if;

  update public.loan_guest_purchases
  set status = 'paid',
      stripe_checkout_session_id = p_session_id,
      email = normalized,
      paid_at = now()
  where id = row.id;

  return row.scenario;
end;
$$;

comment on function public.claim_loan_guest_purchase(uuid, text, text, text, text) is
  'Marks one prepared purchase paid for the Checkout Session the app already verified with Stripe. A session id cannot be attached to a second purchase or a different scenario hash.';

revoke all on function public.claim_loan_guest_purchase(uuid, text, text, text, text) from public;
grant execute on function public.claim_loan_guest_purchase(uuid, text, text, text, text) to anon, authenticated;

create or replace function public.fetch_loan_guest_purchase_by_session(
  p_session_id text,
  p_token text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  expected text;
  presented text;
  row public.loan_guest_purchases%rowtype;
begin
  if p_token is null or char_length(p_token) < 16 then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  select token_sha256 into expected
  from private.loan_unlock_gate
  where id = 1;
  presented := encode(extensions.digest(convert_to(p_token, 'utf8'), 'sha256'), 'hex');
  if expected is null or presented is distinct from expected then
    raise exception 'not allowed' using errcode = '42501';
  end if;

  select * into row
  from public.loan_guest_purchases
  where status = 'paid'
    and stripe_checkout_session_id = p_session_id;

  if row.id is null then
    return null;
  end if;
  return jsonb_build_object(
    'id', row.id,
    'scenario', row.scenario,
    'scenario_sha256', row.scenario_sha256,
    'email', row.email,
    'stripe_checkout_session_id', row.stripe_checkout_session_id
  );
end;
$$;

revoke all on function public.fetch_loan_guest_purchase_by_session(text, text) from public;
grant execute on function public.fetch_loan_guest_purchase_by_session(text, text) to anon, authenticated;

create or replace function public.fetch_loan_guest_purchases_by_email(
  p_email text,
  p_token text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  expected text;
  presented text;
  normalized text;
begin
  if p_token is null or char_length(p_token) < 16 then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  select token_sha256 into expected
  from private.loan_unlock_gate
  where id = 1;
  presented := encode(extensions.digest(convert_to(p_token, 'utf8'), 'sha256'), 'hex');
  if expected is null or presented is distinct from expected then
    raise exception 'not allowed' using errcode = '42501';
  end if;
  normalized := lower(btrim(coalesce(p_email, '')));
  return coalesce(
    (
      select jsonb_agg(
        jsonb_build_object(
          'id', id,
          'scenario', scenario,
          'scenario_sha256', scenario_sha256,
          'email', email,
          'stripe_checkout_session_id', stripe_checkout_session_id
        )
        order by paid_at desc
      )
      from public.loan_guest_purchases
      where status = 'paid'
        and email = normalized
    ),
    '[]'::jsonb
  );
end;
$$;

revoke all on function public.fetch_loan_guest_purchases_by_email(text, text) from public;
grant execute on function public.fetch_loan_guest_purchases_by_email(text, text) to anon, authenticated;
