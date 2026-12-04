-- Notary Pay Score tables, row-level security, and the public aggregate.
-- NOT APPLIED. Review, then run in the Supabase SQL editor. Safe to run more than once.
-- Does not change user_profiles, scenarios, loan_scenarios, dealer_fee_quotes, or unlocks.
--
-- Thresholds. Keep in sync with apps/notary-pay-score/thresholds.py:
--   MIN_POOLED_JOBS = 5
--   MIN_DISTINCT_NOTARIES = 3
--   MAX_LARGEST_NOTARY_SHARE = 0.50  (withhold when v_largest * 2 > v_jobs)
--   DAY_BUCKET = 5
--   PCT_BUCKET = 5
--
-- The aggregate functions are security definer because a caller must not read
-- another notary's rows. They return rounded totals only. Below the thresholds
-- every figure is null. They do not return user ids, fees, or dates.
-- Anonymous lookup is intentional: auth.uid() is not required to read a figure.
-- Direct table access still requires the signed-in user to own the row.

create schema if not exists extensions;
create extension if not exists pgcrypto with schema extensions;

create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

-- ---------------------------------------------------------------------------
-- Name key. Keep in sync with engine.normalize_company_key / SUFFIX_TOKENS.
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
  suffixes text[] := array['incorporated','corporation','company','limited','inc','llc','corp','co','ltd','pllc','llp','lp','pc'];
  parts text[];
  token text;
begin
  text_value := lower(coalesce(p_name, ''));
  text_value := replace(text_value, '&', ' and ');
  text_value := btrim(regexp_replace(text_value, '[^a-z0-9]+', ' ', 'g'));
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

revoke all on function private.normalize_company_key(text) from public, anon, authenticated;

-- ---------------------------------------------------------------------------
-- Profiles. Pooling is off until the notary turns it on.
-- ---------------------------------------------------------------------------

create table if not exists public.notary_pay_profiles (
  user_id uuid primary key references auth.users (id) on delete cascade,
  pool_opt_in boolean not null default false,
  pool_opt_in_updated_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

comment on table public.notary_pay_profiles is
  'One row per notary. pool_opt_in defaults to false. No display name is stored.';

create or replace function private.notary_pay_profiles_before_write()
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
  if tg_op = 'UPDATE' and new.pool_opt_in is distinct from old.pool_opt_in then
    new.pool_opt_in_updated_at := now();
  end if;
  new.updated_at := now();
  return new;
end;
$$;

drop trigger if exists notary_pay_profiles_before_write on public.notary_pay_profiles;
create trigger notary_pay_profiles_before_write
  before insert or update on public.notary_pay_profiles
  for each row execute function private.notary_pay_profiles_before_write();

alter table public.notary_pay_profiles enable row level security;
alter table public.notary_pay_profiles force row level security;

drop policy if exists "Users read own notary pay profile" on public.notary_pay_profiles;
create policy "Users read own notary pay profile"
  on public.notary_pay_profiles for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users insert own notary pay profile" on public.notary_pay_profiles;
create policy "Users insert own notary pay profile"
  on public.notary_pay_profiles for insert to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users update own notary pay profile" on public.notary_pay_profiles;
create policy "Users update own notary pay profile"
  on public.notary_pay_profiles for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users delete own notary pay profile" on public.notary_pay_profiles;
create policy "Users delete own notary pay profile"
  on public.notary_pay_profiles for delete to authenticated
  using ((select auth.uid()) = user_id);

revoke all on table public.notary_pay_profiles from public, anon, authenticated;
grant select, insert, update, delete on table public.notary_pay_profiles to authenticated;
grant select, insert, update, delete on table public.notary_pay_profiles to service_role;

-- ---------------------------------------------------------------------------
-- Jobs. No comment, review, or rating column. attested must be true.
-- ---------------------------------------------------------------------------

create table if not exists public.notary_pay_jobs (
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
  constraint notary_pay_jobs_fee_range check (fee_cents >= 0 and fee_cents <= 5000000),
  constraint notary_pay_jobs_attested check (attested),
  constraint notary_pay_jobs_paid_after check (paid_on is null or paid_on >= job_date),
  constraint notary_pay_jobs_name_len check (char_length(btrim(company_name)) between 2 and 120),
  constraint notary_pay_jobs_key_len check (char_length(company_key) >= 2)
);

comment on table public.notary_pay_jobs is
  'A notary''s own signing jobs. No free-text review. company_key is set by the trigger.';

create index if not exists notary_pay_jobs_user_date_idx
  on public.notary_pay_jobs (user_id, job_date desc);

create index if not exists notary_pay_jobs_company_key_idx
  on public.notary_pay_jobs (company_key);

create or replace function private.notary_pay_jobs_before_write()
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
  new.company_name := btrim(regexp_replace(coalesce(new.company_name, ''), '\s+', ' ', 'g'));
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

drop trigger if exists notary_pay_jobs_before_write on public.notary_pay_jobs;
create trigger notary_pay_jobs_before_write
  before insert or update on public.notary_pay_jobs
  for each row execute function private.notary_pay_jobs_before_write();

alter table public.notary_pay_jobs enable row level security;
alter table public.notary_pay_jobs force row level security;

drop policy if exists "Users read own notary pay jobs" on public.notary_pay_jobs;
create policy "Users read own notary pay jobs"
  on public.notary_pay_jobs for select to authenticated
  using ((select auth.uid()) = user_id);

drop policy if exists "Users insert own notary pay jobs" on public.notary_pay_jobs;
create policy "Users insert own notary pay jobs"
  on public.notary_pay_jobs for insert to authenticated
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users update own notary pay jobs" on public.notary_pay_jobs;
create policy "Users update own notary pay jobs"
  on public.notary_pay_jobs for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

drop policy if exists "Users delete own notary pay jobs" on public.notary_pay_jobs;
create policy "Users delete own notary pay jobs"
  on public.notary_pay_jobs for delete to authenticated
  using ((select auth.uid()) = user_id);

revoke all on table public.notary_pay_jobs from public, anon, authenticated;
grant select, insert, update, delete on table public.notary_pay_jobs to authenticated;
grant select, insert, update, delete on table public.notary_pay_jobs to service_role;

-- ---------------------------------------------------------------------------
-- Company responses. Stored for a person to review. Not readable via the API.
-- ---------------------------------------------------------------------------

create table if not exists public.notary_pay_responses (
  id uuid primary key default extensions.gen_random_uuid(),
  company_name text not null,
  company_key text not null,
  contact_email text not null,
  message text not null,
  status text not null default 'pending_review',
  submitted_by uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now(),
  constraint notary_pay_responses_status check (status in ('pending_review', 'reviewed', 'closed')),
  constraint notary_pay_responses_message_len check (char_length(message) between 10 and 2000),
  constraint notary_pay_responses_name_len check (char_length(btrim(company_name)) between 2 and 120)
);

comment on table public.notary_pay_responses is
  'Company correction requests. The app never selects this table. Status changes happen in the SQL editor. See apps/notary-pay-score/ADMIN_REVIEW.md.';

alter table public.notary_pay_responses enable row level security;
alter table public.notary_pay_responses force row level security;

-- No select, update, or delete policy for anon or authenticated.
-- Inserts go through submit_company_response, not a table grant.

revoke all on table public.notary_pay_responses from public, anon, authenticated;
grant select, update on table public.notary_pay_responses to service_role;

create or replace function public.submit_company_response(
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
begin
  clean_name := btrim(regexp_replace(coalesce(p_company_name, ''), '\s+', ' ', 'g'));
  clean_email := btrim(coalesce(p_contact_email, ''));
  clean_message := btrim(coalesce(p_message, ''));
  clean_key := private.normalize_company_key(clean_name);
  if char_length(clean_name) < 2 or char_length(clean_name) > 120 or char_length(clean_key) < 2 then
    raise exception 'enter a company name' using errcode = '22023';
  end if;
  if clean_email !~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$' then
    raise exception 'enter a contact email' using errcode = '22023';
  end if;
  if char_length(clean_message) < 10 or char_length(clean_message) > 2000 then
    raise exception 'enter a message of at least 10 characters' using errcode = '22023';
  end if;
  insert into public.notary_pay_responses (
    company_name, company_key, contact_email, message, status, submitted_by
  ) values (
    clean_name, clean_key, clean_email, clean_message, 'pending_review', auth.uid()
  )
  returning id into new_id;
  return new_id;
end;
$$;

comment on function public.submit_company_response(text, text, text) is
  'Stores a company response for admin review. Always pending_review. Returns only the id, never the message.';

revoke all on function public.submit_company_response(text, text, text) from public;
grant execute on function public.submit_company_response(text, text, text) to anon, authenticated, service_role;

-- ---------------------------------------------------------------------------
-- Public figure. Thresholds are applied here, not only in the app.
-- ---------------------------------------------------------------------------

create or replace function public.company_pay_score(p_company_key text)
returns table (
  company_key text,
  display_name text,
  enough_data boolean,
  avg_days_to_pay integer,
  paid_within_30_pct integer,
  paid_within_60_pct integer,
  paid_within_90_pct integer,
  unpaid_past_90_pct integer,
  sample_bucket text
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
  company_key := v_key;
  display_name := null;
  enough_data := false;
  avg_days_to_pay := null;
  paid_within_30_pct := null;
  paid_within_60_pct := null;
  paid_within_90_pct := null;
  unpaid_past_90_pct := null;
  sample_bucket := null;

  if char_length(v_key) < 2 then
    return next;
    return;
  end if;

  select count(*)::integer, count(distinct j.user_id)::integer
    into v_jobs, v_notaries
  from public.notary_pay_jobs as j
  join public.notary_pay_profiles as p
    on p.user_id = j.user_id
   and p.pool_opt_in
  where j.company_key = v_key;

  select coalesce(max(per_user.cnt), 0)::integer
    into v_largest
  from (
    select count(*) as cnt
    from public.notary_pay_jobs as j
    join public.notary_pay_profiles as p
      on p.user_id = j.user_id
     and p.pool_opt_in
    where j.company_key = v_key
    group by j.user_id
  ) as per_user;

  -- MIN_POOLED_JOBS = 5, MIN_DISTINCT_NOTARIES = 3, share above 0.50.
  if v_jobs < 5 or v_notaries < 3 or v_largest * 2 > v_jobs then
    return next;
    return;
  end if;

  select j.company_name
    into v_name
  from public.notary_pay_jobs as j
  join public.notary_pay_profiles as p
    on p.user_id = j.user_id
   and p.pool_opt_in
  where j.company_key = v_key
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
  from public.notary_pay_jobs as j
  join public.notary_pay_profiles as p
    on p.user_id = j.user_id
   and p.pool_opt_in
  where j.company_key = v_key;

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
    when v_jobs < 10 then '5-9'
    when v_jobs < 25 then '10-24'
    when v_jobs < 50 then '25-49'
    when v_jobs < 100 then '50-99'
    else '100+'
  end;
  return next;
end;
$$;

comment on function public.company_pay_score(text) is
  'Rounded pooled figures for one company. Returns null figures when the sample is below the thresholds. No per-job rows.';

revoke all on function public.company_pay_score(text) from public;
grant execute on function public.company_pay_score(text) to anon, authenticated, service_role;

create or replace function public.company_pay_score_catalog()
returns table (
  company_key text,
  display_name text,
  enough_data boolean,
  avg_days_to_pay integer,
  paid_within_30_pct integer,
  paid_within_60_pct integer,
  paid_within_90_pct integer,
  unpaid_past_90_pct integer,
  sample_bucket text
)
language sql
stable
security definer
set search_path = ''
as $$
  select scored.company_key,
         scored.display_name,
         scored.enough_data,
         scored.avg_days_to_pay,
         scored.paid_within_30_pct,
         scored.paid_within_60_pct,
         scored.paid_within_90_pct,
         scored.unpaid_past_90_pct,
         scored.sample_bucket
  from (
    select distinct j.company_key as key
    from public.notary_pay_jobs as j
    join public.notary_pay_profiles as p
      on p.user_id = j.user_id
     and p.pool_opt_in
  ) as keys
  cross join lateral public.company_pay_score(keys.key) as scored
  where scored.enough_data;
$$;

comment on function public.company_pay_score_catalog() is
  'Companies that clear the publication thresholds. Below-threshold names are omitted.';

revoke all on function public.company_pay_score_catalog() from public;
grant execute on function public.company_pay_score_catalog() to anon, authenticated, service_role;

create or replace function public.search_company_names(p_query text)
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
  v_query text := private.normalize_company_key(p_query);
begin
  if char_length(v_query) < 2 then
    return;
  end if;
  return query
  select scored.company_key, scored.display_name
  from public.company_pay_score_catalog() as scored
  where scored.company_key like '%' || v_query || '%'
     or private.normalize_company_key(scored.display_name) like '%' || v_query || '%'
  order by scored.display_name
  limit 8;
end;
$$;

comment on function public.search_company_names(text) is
  'Published company names only, so a rare name from one notary is not suggested.';

revoke all on function public.search_company_names(text) from public;
grant execute on function public.search_company_names(text) to anon, authenticated, service_role;

-- security_invoker so the view does not add a second bypass. The function it
-- calls is the only place rows are aggregated, and it already applies the gates.
create or replace view public.notary_pay_company_scores
with (security_invoker = true) as
select company_key,
       display_name,
       enough_data,
       avg_days_to_pay,
       paid_within_30_pct,
       paid_within_60_pct,
       paid_within_90_pct,
       unpaid_past_90_pct,
       sample_bucket
from public.company_pay_score_catalog();

comment on view public.notary_pay_company_scores is
  'Published company figures. security_invoker view over company_pay_score_catalog().';

revoke all on table public.notary_pay_company_scores from public, anon, authenticated;
grant select on table public.notary_pay_company_scores to anon, authenticated, service_role;
