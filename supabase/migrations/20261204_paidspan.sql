-- Paidspan tables, row-level security, and the public aggregate.
-- NOT APPLIED. Review, then run in the Supabase SQL editor. Safe to run more than once.
-- Does not change user_profiles, scenarios, loan_scenarios, dealer_fee_quotes, or unlocks.
--
-- Thresholds. Keep in sync with apps/paidspan/thresholds.py:
--   MIN_POOLED_JOBS = 10
--   MIN_DISTINCT_NOTARIES = 5
--   MAX_LARGEST_NOTARY_SHARE = 0.25  (withhold when v_largest * 4 > v_jobs)
--   MIN_PAID_JOBS = 3
--   POOL_WINDOW_MONTHS = 24
--   DAY_BUCKET = 5
--   PCT_BUCKET = 5
--   NAME_MAX_LENGTH = 60
--   RESPONSE_EMAIL_DAILY_LIMIT = 3
--
-- The aggregate functions are security definer because a caller must not read
-- another notary's rows. They return rounded totals only. Below the thresholds
-- every figure is null. They do not return user ids, fees, or dates.
-- Lookup requires a signed-in user: anon cannot execute the functions or read
-- the view, and each function rejects a null auth.uid().
-- Direct table access still requires the signed-in user to own the row.

create schema if not exists extensions;
create extension if not exists pgcrypto with schema extensions;

create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

-- ---------------------------------------------------------------------------
-- Name key. Suffixes stay in the stored key. search_name_key strips them
-- only for suggestions. Keep both in sync with engine.py.
-- ---------------------------------------------------------------------------

create or replace function private.normalize_company_key(p_name text)
returns text
language plpgsql
immutable
security invoker
set search_path = ''
as $$
declare
  text_value text;
begin
  text_value := lower(coalesce(p_name, ''));
  text_value := replace(text_value, '&', ' and ');
  text_value := btrim(regexp_replace(text_value, '[^a-z0-9]+', ' ', 'g'));
  text_value := btrim(regexp_replace(text_value, '\s+', ' ', 'g'));
  return text_value;
end;
$$;

revoke all on function private.normalize_company_key(text) from public, anon, authenticated;

create or replace function private.search_name_key(p_name text)
returns text
language plpgsql
immutable
security invoker
set search_path = ''
as $$
declare
  text_value text;
  suffixes text[] := array['incorporated','corporation','company','limited','inc','llc','corp','co','ltd','pllc','llp','lp','pc'];
  parts text[];
  token text;
begin
  text_value := private.normalize_company_key(p_name);
  if text_value = '' then
    return '';
  end if;
  parts := regexp_split_to_array(text_value, '\s+');
  if coalesce(array_length(parts, 1), 0) > 1 and parts[1] = 'the' then
    parts := parts[2:array_length(parts, 1)];
  end if;
  loop
    exit when coalesce(array_length(parts, 1), 0) < 2;
    if array_length(parts, 1) > 3
       and parts[array_length(parts, 1) - 2] = 'l'
       and parts[array_length(parts, 1) - 1] = 'l'
       and parts[array_length(parts, 1)] = 'c' then
      parts := parts[1:array_length(parts, 1) - 3];
      continue;
    end if;
    if array_length(parts, 1) > 2
       and parts[array_length(parts, 1) - 1] = 'p'
       and parts[array_length(parts, 1)] = 'c' then
      parts := parts[1:array_length(parts, 1) - 2];
      continue;
    end if;
    token := parts[array_length(parts, 1)];
    if token = any (suffixes) then
      parts := parts[1:array_length(parts, 1) - 1];
      continue;
    end if;
    exit;
  end loop;
  return btrim(array_to_string(parts, ' '));
end;
$$;

revoke all on function private.search_name_key(text) from public, anon, authenticated;

create or replace function private.assert_plain_company_name(p_name text)
returns text
language plpgsql
immutable
security invoker
set search_path = ''
as $$
declare
  cleaned text;
  folded text;
  words text[] := array['scam','scammer','fraud','fraudulent','deadbeat','thief','thieves','crook','nonpayer','swindle','stiffed','lawsuit','criminal','dishonest','unethical','beware','worst','cheat','cheated','stealing','stole','ripoff'];
  phrases text[] := array['dead beat','never pays','never paid','never pay','does not pay','doesnt pay','dont pay','will not pay','wont pay','slow pay','rip off'];
  word text;
  phrase text;
begin
  cleaned := btrim(regexp_replace(coalesce(p_name, ''), '\s+', ' ', 'g'));
  if char_length(cleaned) < 2 or char_length(cleaned) > 60 then
    raise exception 'enter a company name' using errcode = '22023';
  end if;
  if cleaned !~ '^[A-Za-z0-9][A-Za-z0-9 &'',.\-]*$' then
    raise exception 'use a plain company name' using errcode = '22023';
  end if;
  if cleaned ~* '(https?://|www\.|[a-z0-9-]+\.(com|net|org|io|co|biz)\M)' or position('@' in cleaned) > 0 then
    raise exception 'use a plain company name' using errcode = '22023';
  end if;
  if length(regexp_replace(cleaned, '\D', '', 'g')) >= 7 then
    raise exception 'use a plain company name' using errcode = '22023';
  end if;
  if (length(cleaned) - length(replace(cleaned, '. ', ''))) / length('. ') > 1 then
    raise exception 'use a plain company name' using errcode = '22023';
  end if;
  folded := lower(replace(replace(cleaned, '''', ''), '’', ''));
  folded := btrim(regexp_replace(folded, '[^a-z0-9]+', ' ', 'g'));
  foreach phrase in array phrases loop
    if position(phrase in folded) > 0 then
      raise exception 'use a plain company name' using errcode = '22023';
    end if;
  end loop;
  foreach word in array words loop
    if folded ~ ('\m' || word || '\M') then
      raise exception 'use a plain company name' using errcode = '22023';
    end if;
  end loop;
  return cleaned;
end;
$$;

revoke all on function private.assert_plain_company_name(text) from public, anon, authenticated;

-- ---------------------------------------------------------------------------
-- Profiles. Pooling is off until the notary turns it on.
-- ---------------------------------------------------------------------------

create table if not exists public.paidspan_profiles (
  user_id uuid primary key references auth.users (id) on delete cascade,
  pool_opt_in boolean not null default false,
  pool_opt_in_updated_at timestamptz,
  terms_accepted_at timestamptz,
  terms_version text,
  email text,
  email_verified boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table public.paidspan_profiles is
  'One row per notary. pool_opt_in defaults to false. No display name is stored.';

create or replace function private.paidspan_profiles_before_write()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    if session_user not in ('postgres', 'supabase_admin') then
      raise exception 'login required' using errcode = '28000';
    end if;
  else
    new.user_id := auth.uid();
  end if;
  if auth.uid() is not null and tg_op = 'INSERT' then
    if new.terms_accepted_at is null or new.terms_version is null or char_length(btrim(new.terms_version)) < 4 then
      raise exception 'terms acceptance is required' using errcode = '22023';
    end if;
    select private.normalize_account_email(u.email) into new.email
    from auth.users as u
    where u.id = auth.uid();
    new.email_verified := exists (
      select 1 from auth.users as u
      where u.id = auth.uid() and u.email_confirmed_at is not null
    );
    if new.email is not null and private.email_is_disposable(new.email) then
      raise exception 'use a regular email address' using errcode = '22023';
    end if;
    new.created_at := now();
  end if;
  if auth.uid() is not null and tg_op = 'UPDATE' then
    new.email_verified := exists (
      select 1 from auth.users as u
      where u.id = auth.uid() and u.email_confirmed_at is not null
    );
  end if;
  if tg_op = 'UPDATE' and auth.uid() is not null then
    new.terms_accepted_at := coalesce(new.terms_accepted_at, old.terms_accepted_at);
    new.terms_version := coalesce(new.terms_version, old.terms_version);
  end if;
  -- Personal-only launch: a signed-in user cannot opt in. A later version
  -- requires a fresh opt-in after pooling_enabled is set true.
  if to_regclass('private.paidspan_launch') is not null
     and not coalesce((select pooling_enabled from private.paidspan_launch where id = 1), false) then
    new.pool_opt_in := false;
  end if;
  if tg_op = 'UPDATE' and new.pool_opt_in is distinct from old.pool_opt_in then
    new.pool_opt_in_updated_at := now();
  end if;
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists paidspan_profiles_before_write on public.paidspan_profiles;
create trigger paidspan_profiles_before_write
  before insert or update on public.paidspan_profiles
  for each row execute function private.paidspan_profiles_before_write();

alter table public.paidspan_profiles enable row level security;
alter table public.paidspan_profiles force row level security;

drop policy if exists "Users read own paidspan profile" on public.paidspan_profiles;
create policy "Users read own paidspan profile"
  on public.paidspan_profiles for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users insert own paidspan profile" on public.paidspan_profiles;
create policy "Users insert own paidspan profile"
  on public.paidspan_profiles for insert to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users update own paidspan profile" on public.paidspan_profiles;
create policy "Users update own paidspan profile"
  on public.paidspan_profiles for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users delete own paidspan profile" on public.paidspan_profiles;
create policy "Users delete own paidspan profile"
  on public.paidspan_profiles for delete to authenticated
  using ((select auth.uid()) = user_id);

revoke all on table public.paidspan_profiles from public, anon, authenticated;
grant select, insert, update, delete on table public.paidspan_profiles to authenticated;
grant select, insert, update, delete on table public.paidspan_profiles to service_role;

create unique index if not exists paidspan_profiles_email_idx
  on public.paidspan_profiles (lower(email))
  where email is not null;

create or replace function private.normalize_account_email(p_email text)
returns text
language plpgsql
immutable
security invoker
set search_path = ''
as $$
declare
  clean text := lower(btrim(coalesce(p_email, '')));
  local_part text;
  domain_part text;
begin
  if position('@' in clean) = 0 then
    return clean;
  end if;
  local_part := split_part(clean, '@', 1);
  domain_part := split_part(clean, '@', 2);
  if domain_part in ('gmail.com', 'googlemail.com') then
    local_part := replace(split_part(local_part, '+', 1), '.', '');
    domain_part := 'gmail.com';
  elsif domain_part in ('icloud.com', 'me.com', 'mac.com') then
    local_part := split_part(local_part, '+', 1);
    domain_part := 'icloud.com';
  elsif domain_part in (
    'outlook.com', 'hotmail.com', 'live.com', 'msn.com',
    'yahoo.com', 'ymail.com', 'rocketmail.com'
  ) then
    -- Plus-tags only. Dots stay. These domains are not the same inbox.
    local_part := split_part(local_part, '+', 1);
  end if;
  return local_part || '@' || domain_part;
end;
$$;

revoke all on function private.normalize_account_email(text) from public, anon, authenticated;

-- True only for a signup this app created. Other apps on this project omit these keys.
create or replace function private.is_paidspan_signup(p_meta jsonb)
returns boolean
language sql
immutable
security invoker
set search_path = ''
as $$
  select coalesce(p_meta->>'app', '') = 'paidspan'
    and nullif(btrim(coalesce(p_meta->>'terms_version', '')), '') is not null;
$$;

revoke all on function private.is_paidspan_signup(jsonb) from public, anon, authenticated;

create or replace function private.email_is_disposable(p_email text)
returns boolean
language sql
immutable
security invoker
set search_path = ''
as $$
  select lower(split_part(private.normalize_account_email(p_email), '@', 2)) = any (
    array[
      '10minutemail.com', '10minutemail.net', 'burnermail.io', 'discard.email',
      'discardmail.com', 'dispostable.com', 'emailondeck.com', 'fakeinbox.com',
      'fakemail.net', 'getairmail.com', 'getnada.com', 'grr.la',
      'guerrillamail.biz', 'guerrillamail.com', 'guerrillamail.de', 'guerrillamail.info',
      'guerrillamail.net', 'guerrillamail.org', 'guerrillamailblock.com', 'inboxkitten.com',
      'maildrop.cc', 'mailcatch.com', 'mailforspam.com', 'mailinator.com',
      'mailinator.net', 'mailnesia.com', 'mailnull.com', 'mintemail.com',
      'moakt.com', 'mohmal.com', 'mytemp.email', 'sharklasers.com',
      'spam4.me', 'spamgourmet.com', 'temp-mail.io', 'temp-mail.org',
      'tempinbox.com', 'tempmail.com', 'tempmail.net', 'tempmailaddress.com',
      'tempmailo.com', 'throwawaymail.com', 'tmpmail.net', 'tmpmail.org',
      'trash-mail.com', 'trashmail.com', 'trashmail.de', 'trashmail.net',
      'yopmail.com', 'yopmail.fr', 'yopmail.net'
    ]
  );
$$;

revoke all on function private.email_is_disposable(text) from public, anon, authenticated;

-- ---------------------------------------------------------------------------
-- Jobs. No comment, review, or rating column. attested must be true.
-- ---------------------------------------------------------------------------

create table if not exists public.paidspan_jobs (
  id uuid primary key default extensions.gen_random_uuid(),
  user_id uuid not null references auth.users (id) on delete cascade,
  company_name text not null,
  company_key text not null,
  job_date date not null,
  fee_cents integer not null,
  paid_on date,
  attested boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint paidspan_jobs_fee_range check (fee_cents >= 0 and fee_cents <= 5000000),
  constraint paidspan_jobs_attested check (attested),
  constraint paidspan_jobs_paid_after check (paid_on is null or paid_on >= job_date),
  constraint paidspan_jobs_name_len check (char_length(btrim(company_name)) between 2 and 60),
  constraint paidspan_jobs_key_len check (char_length(company_key) >= 2)
);

comment on table public.paidspan_jobs is
  'A notary''s own signing jobs. No free-text review. company_key is set by the trigger.';

create index if not exists paidspan_jobs_user_date_idx
  on public.paidspan_jobs (user_id, job_date desc);

create index if not exists paidspan_jobs_company_key_idx
  on public.paidspan_jobs (company_key);

create unique index if not exists paidspan_jobs_one_entry_idx
  on public.paidspan_jobs (user_id, company_key, job_date, fee_cents);

create or replace function private.paidspan_jobs_before_write()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    if session_user not in ('postgres', 'supabase_admin') then
      raise exception 'login required' using errcode = '28000';
    end if;
  else
    new.user_id := auth.uid();
    if not exists (
      select 1 from auth.users as u
      where u.id = auth.uid() and u.email_confirmed_at is not null
    ) then
      raise exception 'confirm your email' using errcode = '28000';
    end if;
  end if;
  new.company_name := private.assert_plain_company_name(new.company_name);
  new.company_key := private.normalize_company_key(new.company_name);
  if new.company_key is null or char_length(new.company_key) < 2 then
    raise exception 'enter a company name' using errcode = '22023';
  end if;
  if new.job_date is null or new.job_date > current_date then
    raise exception 'job date cannot be in the future' using errcode = '22023';
  end if;
  if new.paid_on is not null and (new.paid_on < new.job_date or new.paid_on > current_date) then
    raise exception 'paid date must be on or after the job date and not in the future' using errcode = '22023';
  end if;
  if new.attested is distinct from true then
    raise exception 'attestation is required' using errcode = '22023';
  end if;
  new.updated_at := now();
  if tg_op = 'INSERT' and new.created_at is null then
    new.created_at := now();
  end if;
  return new;
end;
$$;

drop trigger if exists paidspan_jobs_before_write on public.paidspan_jobs;
create trigger paidspan_jobs_before_write
  before insert or update on public.paidspan_jobs
  for each row execute function private.paidspan_jobs_before_write();

alter table public.paidspan_jobs enable row level security;
alter table public.paidspan_jobs force row level security;

drop policy if exists "Users read own paidspan jobs" on public.paidspan_jobs;
create policy "Users read own paidspan jobs"
  on public.paidspan_jobs for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users insert own paidspan jobs" on public.paidspan_jobs;
create policy "Users insert own paidspan jobs"
  on public.paidspan_jobs for insert to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users update own paidspan jobs" on public.paidspan_jobs;
create policy "Users update own paidspan jobs"
  on public.paidspan_jobs for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users delete own paidspan jobs" on public.paidspan_jobs;
create policy "Users delete own paidspan jobs"
  on public.paidspan_jobs for delete to authenticated
  using ((select auth.uid()) = user_id);

revoke all on table public.paidspan_jobs from public, anon, authenticated;
grant select, insert, update, delete on table public.paidspan_jobs to authenticated;
grant select, insert, update, delete on table public.paidspan_jobs to service_role;

-- ---------------------------------------------------------------------------
-- Company responses. Stored for a person to review. Not readable via the API.
-- ---------------------------------------------------------------------------

create table if not exists public.paidspan_responses (
  id uuid primary key default extensions.gen_random_uuid(),
  company_name text not null,
  company_key text not null,
  contact_email text not null,
  message text not null,
  status text not null default 'pending_review',
  dispute_open boolean not null default false,
  closed_at timestamptz,
  submitted_by uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now(),
  constraint paidspan_responses_status check (status in ('pending_review', 'reviewed', 'closed')),
  constraint paidspan_responses_message_len check (char_length(message) between 10 and 2000),
  constraint paidspan_responses_name_len check (char_length(btrim(company_name)) between 2 and 60)
);

comment on table public.paidspan_responses is
  'Company correction requests. The app never selects this table. Status changes happen in the SQL editor. See apps/paidspan/ADMIN_REVIEW.md.';

alter table public.paidspan_responses enable row level security;
alter table public.paidspan_responses force row level security;

-- No select, update, or delete policy for anon or authenticated.
-- Inserts go through submit_paidspan_response, not a table grant.

revoke all on table public.paidspan_responses from public, anon, authenticated;
grant select, update on table public.paidspan_responses to service_role;

create or replace function private.paidspan_responses_before_write()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if new.status = 'closed' and new.closed_at is null
     and (tg_op = 'INSERT' or old.status is distinct from 'closed') then
    new.closed_at := now();
  end if;
  if new.dispute_open is null then
    new.dispute_open := false;
  end if;
  return new;
end;
$$;

drop trigger if exists paidspan_responses_before_write on public.paidspan_responses;
create trigger paidspan_responses_before_write
  before insert or update on public.paidspan_responses
  for each row execute function private.paidspan_responses_before_write();

revoke all on function private.paidspan_responses_before_write() from public, anon, authenticated;

create or replace function public.submit_paidspan_response(
  p_company_name text,
  p_contact_email text,
  p_message text
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  new_id uuid;
  clean_name text;
  clean_email text;
  clean_message text;
  clean_key text;
  recent_count integer;
begin
  if to_regclass('private.paidspan_launch') is not null
     and not coalesce((select pooling_enabled from private.paidspan_launch where id = 1), false) then
    raise exception 'not available' using errcode = '42501';
  end if;
  clean_name := private.assert_plain_company_name(p_company_name);
  clean_email := btrim(coalesce(p_contact_email, ''));
  clean_message := btrim(coalesce(p_message, ''));
  clean_key := private.normalize_company_key(clean_name);
  if char_length(clean_key) < 2 then
    raise exception 'enter a company name' using errcode = '22023';
  end if;
  if clean_email !~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$' then
    raise exception 'enter a contact email' using errcode = '22023';
  end if;
  if char_length(clean_message) < 10 or char_length(clean_message) > 2000 then
    raise exception 'enter a message of at least 10 characters' using errcode = '22023';
  end if;
  select count(*)::integer into recent_count
  from public.paidspan_responses
  where lower(contact_email) = lower(clean_email)
    and created_at >= now() - interval '1 day';
  if recent_count >= 3 then
    raise exception 'too many requests today' using errcode = '22023';
  end if;
  insert into public.paidspan_responses (
    company_name, company_key, contact_email, message, status, submitted_by
  ) values (
    clean_name, clean_key, clean_email, clean_message, 'pending_review', auth.uid()
  )
  returning id into new_id;
  return new_id;
end;
$$;

comment on function public.submit_paidspan_response(text, text, text) is
  'Stores a company response for admin review. Always pending_review. Returns only the id, never the message.';

revoke all on function public.submit_paidspan_response(text, text, text) from public;
grant execute on function public.submit_paidspan_response(text, text, text) to anon, authenticated, service_role;

create or replace function public.delete_expired_paidspan_responses()
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  removed integer;
begin
  delete from public.paidspan_responses
  where status = 'closed'
    and dispute_open = false
    and closed_at is not null
    and closed_at < now() - interval '24 months';
  get diagnostics removed = row_count;
  delete from public.paidspan_signups
  where consumed_at is null
    and created_at < now() - interval '1 hour';
  return removed;
end;
$$;

comment on function public.delete_expired_paidspan_responses() is
  'Deletes closed company responses 24 months after closed_at, unless dispute_open is true. Also deletes Paidspan signup reservations that were never confirmed and are older than 1 hour. Scheduled daily when pg_cron is installed.';

revoke all on function public.delete_expired_paidspan_responses() from public, anon, authenticated;
grant execute on function public.delete_expired_paidspan_responses() to service_role;

-- pg_cron must be enabled. Supabase: Database → Extensions → pg_cron, then run this file.
-- This fails loudly when the extension cannot be created.
create extension if not exists pg_cron;

do $$
begin
  if not exists (select 1 from cron.job where jobname = 'paidspan-daily-cleanup') then
    perform cron.schedule(
      'paidspan-daily-cleanup',
      '15 7 * * *',
      $job$select public.delete_expired_paidspan_responses()$job$
    );
  end if;
end $$;

-- ---------------------------------------------------------------------------
-- Public figure. Thresholds are applied here, not only in the app.
-- Signed-in users only. anon has no execute grant.
-- ---------------------------------------------------------------------------

create or replace function private.pool_contributor(p_user uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from auth.users as u
    where u.id = p_user
      and u.email_confirmed_at is not null
      and u.created_at <= (now() - interval '7 days')
      and (
        select count(*)
        from public.paidspan_jobs as j
        where j.user_id = u.id
      ) >= 3
  );
$$;

revoke all on function private.pool_contributor(uuid) from public, anon, authenticated;

drop view if exists public.paidspan_company_scores;
drop function if exists public.paidspan_score_catalog();
drop function if exists public.paidspan_score(text);

create or replace function public.paidspan_score(p_company_key text)
returns table (
  company_key text,
  display_name text,
  enough_data boolean,
  avg_days_to_pay integer,
  paid_within_30_pct integer,
  paid_within_60_pct integer,
  paid_within_90_pct integer,
  unpaid_past_90_pct integer,
  sample_bucket text,
  paid_sample_bucket text
)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  v_key text := btrim(coalesce(p_company_key, ''));
  v_jobs integer := 0;
  v_notaries integer := 0;
  v_largest integer := 0;
  v_paid integer := 0;
  v_avg numeric;
  v_30 integer := 0;
  v_60 integer := 0;
  v_90 integer := 0;
  v_unpaid90 integer := 0;
  v_name text;
begin
  if to_regclass('private.paidspan_launch') is not null
     and not coalesce((select pooling_enabled from private.paidspan_launch where id = 1), false) then
    return;
  end if;

  company_key := v_key;
  display_name := null;
  enough_data := false;
  avg_days_to_pay := null;
  paid_within_30_pct := null;
  paid_within_60_pct := null;
  paid_within_90_pct := null;
  unpaid_past_90_pct := null;
  sample_bucket := null;
  paid_sample_bucket := null;

  if auth.uid() is null then
    raise exception 'login required' using errcode = '28000';
  end if;
  if not exists (
    select 1 from auth.users as u
    where u.id = auth.uid() and u.email_confirmed_at is not null
  ) then
    raise exception 'confirm your email' using errcode = '28000';
  end if;

  if char_length(v_key) < 2 then
    return next;
    return;
  end if;

  select count(*)::integer,
         count(distinct j.user_id)::integer,
         count(*) filter (where j.paid_on is not null)::integer
    into v_jobs, v_notaries, v_paid
  from public.paidspan_jobs as j
  join public.paidspan_profiles as p
    on p.user_id = j.user_id
   and p.pool_opt_in
   and private.pool_contributor(j.user_id)
  where j.company_key = v_key
    and j.job_date >= (current_date - interval '24 months');

  select coalesce(max(per_user.cnt), 0)::integer
    into v_largest
  from (
    select count(*) as cnt
    from public.paidspan_jobs as j
    join public.paidspan_profiles as p
      on p.user_id = j.user_id
     and p.pool_opt_in
   and private.pool_contributor(j.user_id)
    where j.company_key = v_key
      and j.job_date >= (current_date - interval '24 months')
    group by j.user_id
  ) as per_user;

  -- 10 jobs, 5 notaries, more than 25% blocks (v_largest * 4 > v_jobs), 3 paid jobs.
  if v_jobs < 10 or v_notaries < 5 or v_largest * 4 > v_jobs or v_paid < 3 then
    return next;
    return;
  end if;

  select j.company_name
    into v_name
  from public.paidspan_jobs as j
  join public.paidspan_profiles as p
    on p.user_id = j.user_id
   and p.pool_opt_in
   and private.pool_contributor(j.user_id)
  where j.company_key = v_key
    and j.job_date >= (current_date - interval '24 months')
  group by j.company_name
  order by count(*) desc, j.company_name asc
  limit 1;

  select
    count(*) filter (where j.paid_on is not null)::integer,
    avg((j.paid_on - j.job_date)) filter (where j.paid_on is not null),
    count(*) filter (where j.paid_on is not null and (j.paid_on - j.job_date) <= 30)::integer,
    count(*) filter (where j.paid_on is not null and (j.paid_on - j.job_date) <= 60)::integer,
    count(*) filter (where j.paid_on is not null and (j.paid_on - j.job_date) <= 90)::integer,
    count(*) filter (where j.paid_on is null and (current_date - j.job_date) > 90)::integer
  into v_paid, v_avg, v_30, v_60, v_90, v_unpaid90
  from public.paidspan_jobs as j
  join public.paidspan_profiles as p
    on p.user_id = j.user_id
   and p.pool_opt_in
   and private.pool_contributor(j.user_id)
  where j.company_key = v_key
    and j.job_date >= (current_date - interval '24 months');

  enough_data := true;
  display_name := v_name;
  if v_paid > 0 and v_avg is not null then
    avg_days_to_pay := (round(v_avg / 5) * 5)::integer;
  end if;
  paid_within_30_pct := (round((v_30::numeric * 100) / v_jobs / 5) * 5)::integer;
  paid_within_60_pct := (round((v_60::numeric * 100) / v_jobs / 5) * 5)::integer;
  paid_within_90_pct := (round((v_90::numeric * 100) / v_jobs / 5) * 5)::integer;
  unpaid_past_90_pct := (round((v_unpaid90::numeric * 100) / v_jobs / 5) * 5)::integer;
  sample_bucket := case
    when v_jobs < 25 then '10-24'
    when v_jobs < 50 then '25-49'
    when v_jobs < 100 then '50-99'
    else '100+'
  end;
  paid_sample_bucket := case
    when v_paid < 5 then '3-4'
    when v_paid < 10 then '5-9'
    when v_paid < 25 then '10-24'
    when v_paid < 50 then '25-49'
    when v_paid < 100 then '50-99'
    else '100+'
  end;
  return next;
end;
$$;

comment on function public.paidspan_score(text) is
  'Rounded pooled figures for one company. Returns null figures when the sample is below the thresholds. No per-job rows.';

revoke all on function public.paidspan_score(text) from public, anon;
grant execute on function public.paidspan_score(text) to authenticated, service_role;

create or replace function public.paidspan_score_catalog()
returns table (
  company_key text,
  display_name text,
  enough_data boolean,
  avg_days_to_pay integer,
  paid_within_30_pct integer,
  paid_within_60_pct integer,
  paid_within_90_pct integer,
  unpaid_past_90_pct integer,
  sample_bucket text,
  paid_sample_bucket text
)
language plpgsql
stable
security definer
set search_path = ''
as $$
begin
  if to_regclass('private.paidspan_launch') is not null
     and not coalesce((select pooling_enabled from private.paidspan_launch where id = 1), false) then
    return;
  end if;
  if auth.uid() is null then
    raise exception 'login required' using errcode = '28000';
  end if;
  if not exists (
    select 1 from auth.users as u
    where u.id = auth.uid() and u.email_confirmed_at is not null
  ) then
    raise exception 'confirm your email' using errcode = '28000';
  end if;
  return query
  select scored.company_key,
         scored.display_name,
         scored.enough_data,
         scored.avg_days_to_pay,
         scored.paid_within_30_pct,
         scored.paid_within_60_pct,
         scored.paid_within_90_pct,
         scored.unpaid_past_90_pct,
         scored.sample_bucket,
         scored.paid_sample_bucket
  from (
    select distinct j.company_key as key
    from public.paidspan_jobs as j
    join public.paidspan_profiles as p
      on p.user_id = j.user_id
     and p.pool_opt_in
   and private.pool_contributor(j.user_id)
  ) as keys
  cross join lateral public.paidspan_score(keys.key) as scored
  where scored.enough_data;
end;
$$;

comment on function public.paidspan_score_catalog() is
  'Companies that clear the publication thresholds. Below-threshold names are omitted.';

revoke all on function public.paidspan_score_catalog() from public, anon;
grant execute on function public.paidspan_score_catalog() to authenticated, service_role;

create or replace function public.search_paidspan_companies(p_query text)
returns table (
  company_key text,
  display_name text
)
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  v_query text := private.search_name_key(p_query);
begin
  if to_regclass('private.paidspan_launch') is not null
     and not coalesce((select pooling_enabled from private.paidspan_launch where id = 1), false) then
    return;
  end if;
  if auth.uid() is null then
    raise exception 'login required' using errcode = '28000';
  end if;
  if not exists (
    select 1 from auth.users as u
    where u.id = auth.uid() and u.email_confirmed_at is not null
  ) then
    raise exception 'confirm your email' using errcode = '28000';
  end if;
  if char_length(v_query) < 2 then
    return;
  end if;
  return query
  select scored.company_key, scored.display_name
  from public.paidspan_score_catalog() as scored
  where private.search_name_key(scored.company_key) like '%' || v_query || '%'
     or private.search_name_key(scored.display_name) like '%' || v_query || '%'
  order by scored.display_name
  limit 8;
end;
$$;

comment on function public.search_paidspan_companies(text) is
  'Published company names only, so a rare name from one notary is not suggested.';

revoke all on function public.search_paidspan_companies(text) from public, anon;
grant execute on function public.search_paidspan_companies(text) to authenticated, service_role;

-- security_invoker so the view does not add a second bypass. The function it
-- calls is the only place rows are aggregated, and it already applies the gates.
create or replace view public.paidspan_company_scores
with (security_invoker = true) as
select company_key,
       display_name,
       enough_data,
       avg_days_to_pay,
       paid_within_30_pct,
       paid_within_60_pct,
       paid_within_90_pct,
       unpaid_past_90_pct,
       sample_bucket,
       paid_sample_bucket
from public.paidspan_score_catalog();

comment on view public.paidspan_company_scores is
  'Published company figures. security_invoker view over paidspan_score_catalog().';

revoke all on table public.paidspan_company_scores from public, anon, authenticated;
grant select on table public.paidspan_company_scores to authenticated, service_role;

-- Signup record. Written by the auth.users trigger for Paidspan signups only.
-- consumed_at stays null until the email is confirmed. Those unused reservations
-- are deleted after 1 hour. A confirmed row stays until the person deletes it.
create table if not exists public.paidspan_signups (
  id uuid primary key default extensions.gen_random_uuid(),
  email text not null,
  normalized_email text not null,
  user_id uuid,
  terms_accepted_at timestamptz,
  terms_version text,
  consumed_at timestamptz,
  created_at timestamptz not null default now()
);

create unique index if not exists paidspan_signups_email_idx
  on public.paidspan_signups (normalized_email);

alter table public.paidspan_signups enable row level security;
alter table public.paidspan_signups force row level security;
revoke all on table public.paidspan_signups from public, anon, authenticated;
grant select, delete on table public.paidspan_signups to authenticated;
grant select on table public.paidspan_signups to service_role;

drop policy if exists "Users delete own signups" on public.paidspan_signups;
create policy "Users delete own signups"
  on public.paidspan_signups for delete to authenticated
  using ((select auth.uid()) = user_id);

-- Hashed IP and hashed email only. Used for signup and correction-form limits.
create table if not exists public.paidspan_attempts (
  id uuid primary key default extensions.gen_random_uuid(),
  action text not null,
  ip_hash text not null,
  email_hash text,
  created_at timestamptz not null default now(),
  constraint paidspan_attempts_action check (action in ('signup', 'response'))
);

create index if not exists paidspan_attempts_lookup_idx
  on public.paidspan_attempts (action, ip_hash, created_at desc);

alter table public.paidspan_attempts enable row level security;
alter table public.paidspan_attempts force row level security;
revoke all on table public.paidspan_attempts from public, anon, authenticated;

-- HMAC key. Not stored in this file. The operator sets the same secret as
-- PAIDSPAN_HASH_PEPPER: alter database postgres set paidspan.hash_pepper = '...';
create or replace function private.paidspan_hmac(p_value text)
returns text
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  pepper text := nullif(current_setting('paidspan.hash_pepper', true), '');
  cleaned text := lower(btrim(coalesce(p_value, '')));
begin
  if pepper is null or char_length(pepper) < 16 then
    raise exception 'not allowed' using errcode = '28000';
  end if;
  if cleaned = '' then
    return null;
  end if;
  return encode(
    extensions.hmac(convert_to(cleaned, 'utf8'), convert_to(pepper, 'utf8'), 'sha256'),
    'hex'
  );
end;
$$;

revoke all on function private.paidspan_hmac(text) from public, anon, authenticated;

drop function if exists public.record_paidspan_attempt(text, text, text);

create or replace function public.record_paidspan_attempt(
  p_action text,
  p_ip text,
  p_email text
)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_ip_hash text;
  v_email_hash text;
  ip_count integer;
  email_count integer;
begin
  if p_action not in ('signup', 'response') then
    raise exception 'not allowed' using errcode = '22023';
  end if;
  if nullif(btrim(coalesce(p_ip, '')), '') is null then
    raise exception 'not allowed' using errcode = '22023';
  end if;
  v_ip_hash := private.paidspan_hmac(p_ip);
  v_email_hash := private.paidspan_hmac(p_email);
  select count(*)::integer into ip_count
  from public.paidspan_attempts
  where action = p_action
    and ip_hash = v_ip_hash
    and created_at >= now() - interval '1 hour';
  if ip_count >= 5 then
    raise exception 'too many attempts' using errcode = '22023';
  end if;
  if v_email_hash is not null then
    select count(*)::integer into email_count
    from public.paidspan_attempts
    where action = p_action
      and email_hash = v_email_hash
      and created_at >= now() - interval '1 hour';
    if email_count >= 5 then
      raise exception 'too many attempts' using errcode = '22023';
    end if;
  end if;
  insert into public.paidspan_attempts (action, ip_hash, email_hash)
  values (p_action, v_ip_hash, v_email_hash);
end;
$$;

comment on function public.record_paidspan_attempt(text, text, text) is
  'Hashes the IP and email with HMAC-SHA256 and the database pepper, then rejects more than 5 attempts an hour. Does not store the raw IP or a caller-supplied digest.';

revoke all on function public.record_paidspan_attempt(text, text, text) from public;
-- anon keeps execute: the signup form and the company form run before a session exists.
grant execute on function public.record_paidspan_attempt(text, text, text) to anon, authenticated, service_role;

-- Runs when auth.signUp inserts a user. Other apps on this project do not send
-- app=paidspan plus a terms version, and this function returns their row unchanged.
-- Supabase email confirmation must be ON.
create or replace function private.enforce_paidspan_signup()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  normalized text;
  today_count integer;
  accepted_at timestamptz;
  accepted_version text;
  inserted integer;
begin
  if not private.is_paidspan_signup(new.raw_user_meta_data) then
    return new;
  end if;
  normalized := private.normalize_account_email(new.email);
  if normalized !~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$' then
    raise exception 'enter an email address' using errcode = '22023';
  end if;
  if private.email_is_disposable(normalized) then
    raise exception 'use a regular email address' using errcode = '22023';
  end if;
  delete from public.paidspan_signups
  where consumed_at is null
    and created_at < now() - interval '1 hour';
  if exists (
    select 1 from public.paidspan_signups as existing
    where existing.normalized_email = normalized
  ) or exists (
    select 1 from auth.users as existing
    where existing.id is distinct from new.id
      and private.is_paidspan_signup(existing.raw_user_meta_data)
      and private.normalize_account_email(existing.email) = normalized
  ) then
    raise exception 'that email already has an account' using errcode = '23505';
  end if;
  select count(*)::integer into today_count
  from public.paidspan_signups
  where created_at >= now() - interval '1 day';
  if today_count >= 50 then
    raise exception 'daily signup limit' using errcode = '22023';
  end if;
  begin
    accepted_at := nullif(new.raw_user_meta_data->>'terms_accepted_at', '')::timestamptz;
    accepted_version := nullif(new.raw_user_meta_data->>'terms_version', '');
  exception when others then
    accepted_at := null;
    accepted_version := null;
  end;
  insert into public.paidspan_signups (
    email, normalized_email, user_id, terms_accepted_at, terms_version, consumed_at
  ) values (
    new.email,
    normalized,
    new.id,
    accepted_at,
    accepted_version,
    case when new.email_confirmed_at is null then null else now() end
  )
  on conflict (normalized_email) do nothing;
  get diagnostics inserted = row_count;
  if inserted = 0 then
    raise exception 'that email already has an account' using errcode = '23505';
  end if;
  return new;
end;
$$;

revoke all on function private.enforce_paidspan_signup() from public, anon, authenticated;

drop trigger if exists paidspan_before_user_created on auth.users;
create trigger paidspan_before_user_created
  before insert on auth.users
  for each row execute function private.enforce_paidspan_signup();

-- Marks the reservation used once the email is confirmed. Never raises, so a
-- confirmation for any app on this project can still finish.
create or replace function private.consume_paidspan_signup()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not private.is_paidspan_signup(new.raw_user_meta_data) then
    return new;
  end if;
  if new.email_confirmed_at is null then
    return new;
  end if;
  update public.paidspan_signups
  set consumed_at = coalesce(consumed_at, now())
  where user_id = new.id
    and consumed_at is null;
  return new;
end;
$$;

revoke all on function private.consume_paidspan_signup() from public, anon, authenticated;

drop trigger if exists paidspan_consume_signup on auth.users;
create trigger paidspan_consume_signup
  after update of email_confirmed_at on auth.users
  for each row execute function private.consume_paidspan_signup();

create or replace function public.my_signup_terms()
returns table (terms_accepted_at timestamptz, terms_version text)
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is null then
    raise exception 'login required' using errcode = '28000';
  end if;
  return query
  select s.terms_accepted_at, s.terms_version
  from public.paidspan_signups as s
  where s.user_id = auth.uid()
  order by s.created_at desc
  limit 1;
end;
$$;

revoke all on function public.my_signup_terms() from public, anon;
grant execute on function public.my_signup_terms() to authenticated, service_role;

-- Personal-only re-run guard. Re-running this file after 20261205 grants the
-- combined-figure and response functions above, then this block revokes them
-- again while private.paidspan_launch.pooling_enabled is false. It does nothing
-- on a database that has not installed that table.
do $$
begin
  if to_regclass('private.paidspan_launch') is null then
    return;
  end if;
  if coalesce((select pooling_enabled from private.paidspan_launch where id = 1), false) then
    return;
  end if;
  revoke all on function public.submit_paidspan_response(text, text, text) from public, anon, authenticated;
  revoke all on function public.paidspan_score(text) from public, anon, authenticated;
  revoke all on function public.paidspan_score_catalog() from public, anon, authenticated;
  revoke all on function public.search_paidspan_companies(text) from public, anon, authenticated;
  revoke all on table public.paidspan_company_scores from public, anon, authenticated;
  if to_regprocedure('public.paidspan_score_pooled(text)') is not null then
    revoke all on function public.paidspan_score_pooled(text) from public, anon, authenticated;
  end if;
  if to_regprocedure('public.paidspan_score_catalog_pooled()') is not null then
    revoke all on function public.paidspan_score_catalog_pooled() from public, anon, authenticated;
  end if;
  if to_regprocedure('public.search_paidspan_companies_pooled(text)') is not null then
    revoke all on function public.search_paidspan_companies_pooled(text) from public, anon, authenticated;
  end if;
end $$;
