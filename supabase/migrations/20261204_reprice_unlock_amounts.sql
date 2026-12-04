-- Record new loan and dealer unlocks at $1.99 (199 cents).
-- Run this in the Supabase SQL editor. It is safe to run more than once.
-- Do not edit 20261128_loan_unlock_server_write.sql or 20261129_dealer_fee_audit.sql.
-- Those files stay as applied history (900 and 700). This file replaces only the
-- two record functions' amount_cents literals. It does not update existing rows,
-- tables, policies, tokens, or Retirement Audit profiles.
-- It does not create a Stripe product or price.

create or replace function public.record_loan_unlock(p_session_id text, p_token text)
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

  -- The caller cannot choose whose row is written.
  if p_session_id is null or p_session_id !~ '^cs_[A-Za-z0-9_]+$' or char_length(p_session_id) < 8 then
    raise exception 'invalid session' using errcode = '22023';
  end if;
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

  -- One Checkout Session cannot unlock a second account.
  if exists (
    select 1
    from public.unlocks
    where stripe_checkout_session_id = p_session_id
      and user_id is distinct from caller
  ) then
    raise exception 'session already used' using errcode = '23505';
  end if;

  if exists (
    select 1
    from public.unlocks
    where user_id = caller
      and product = 'loan_plan_audit'
  ) then
    return;
  end if;

  insert into public.unlocks (
    user_id,
    product,
    stripe_checkout_session_id,
    paid_at,
    terms_accepted_at,
    amount_cents
  ) values (
    caller,
    'loan_plan_audit',
    p_session_id,
    now(),
    now(),
    199
  );
end;
$$;

comment on function public.record_loan_unlock(text, text) is
  'Writes the signed-in user''s loan_plan_audit unlock after the app has checked the Checkout Session with Stripe. The token must match private.loan_unlock_gate. A wrong token does not write. New rows store 199 cents.';

revoke all on function public.record_loan_unlock(text, text) from public, anon;
grant execute on function public.record_loan_unlock(text, text) to authenticated;

create or replace function public.record_dealer_fee_unlock(p_session_id text, p_token text)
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

  select token_sha256 into expected from private.dealer_fee_unlock_gate where id = 1;

  presented := encode(extensions.digest(convert_to(p_token, 'utf8'), 'sha256'), 'hex');
  if expected is null or presented is distinct from expected then
    raise exception 'not allowed' using errcode = '42501';
  end if;

  -- One Checkout Session cannot unlock a second account (or a second product).
  if exists (
    select 1 from public.unlocks
    where stripe_checkout_session_id = p_session_id
      and (user_id is distinct from caller or product <> 'dealer_fee_audit')
  ) then
    raise exception 'session already used' using errcode = '23505';
  end if;

  if exists (
    select 1 from public.unlocks where user_id = caller and product = 'dealer_fee_audit'
  ) then
    return;
  end if;

  insert into public.unlocks (
    user_id, product, stripe_checkout_session_id, paid_at, terms_accepted_at, amount_cents
  ) values (
    caller, 'dealer_fee_audit', p_session_id, now(), now(), 199
  );
end;
$$;

comment on function public.record_dealer_fee_unlock(text, text) is
  'Writes the signed-in user''s dealer_fee_audit unlock after the app has checked the Checkout Session with Stripe. The token must match private.dealer_fee_unlock_gate. New rows store 199 cents.';

revoke all on function public.record_dealer_fee_unlock(text, text) from public, anon;
grant execute on function public.record_dealer_fee_unlock(text, text) to authenticated;
