-- Paidspan launch v1: personal scores only.
-- Run this after 20261204_paidspan.sql. It is safe to run more than once.
-- It does not drop the pooled functions. It renames them and puts a gate in front.
-- While private.paidspan_launch.pooling_enabled is false, a notary's call returns
-- no combined figure and does not read other notaries' jobs.
-- Job rows stay limited to auth.uid() by the policies in the earlier file.
-- Do not apply this from the app. Jacob runs it in the SQL editor when he chooses.
--
-- To offer combined figures later, after a lawyer review, set the flag, grant the
-- wrappers (not the *_pooled functions) back to authenticated, and set
-- POOLING_ENABLED = True in apps/paidspan/pooling.py:
--   update private.paidspan_launch set pooling_enabled = true where id = 1;
--   grant execute on function public.paidspan_score(text) to authenticated;
--   grant execute on function public.paidspan_score_catalog() to authenticated;
--   grant execute on function public.search_paidspan_companies(text) to authenticated;
--   grant select on table public.paidspan_company_scores to authenticated;

create table if not exists private.paidspan_launch (
  id integer primary key default 1,
  pooling_enabled boolean not null default false,
  constraint paidspan_launch_singleton check (id = 1)
);

revoke all on table private.paidspan_launch from public, anon, authenticated;

insert into private.paidspan_launch (id, pooling_enabled)
values (1, false)
on conflict (id) do nothing;

create or replace function private.paidspan_pooling_enabled()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select coalesce(
    (select pooling_enabled from private.paidspan_launch where id = 1),
    false
  );
$$;

revoke all on function private.paidspan_pooling_enabled() from public, anon, authenticated;

do $$
begin
  if to_regprocedure('public.paidspan_score_pooled(text)') is null
     and to_regprocedure('public.paidspan_score(text)') is not null then
    alter function public.paidspan_score(text) rename to paidspan_score_pooled;
  end if;
  if to_regprocedure('public.paidspan_score_catalog_pooled()') is null
     and to_regprocedure('public.paidspan_score_catalog()') is not null then
    alter function public.paidspan_score_catalog() rename to paidspan_score_catalog_pooled;
  end if;
  if to_regprocedure('public.search_paidspan_companies_pooled(text)') is null
     and to_regprocedure('public.search_paidspan_companies(text)') is not null then
    alter function public.search_paidspan_companies(text) rename to search_paidspan_companies_pooled;
  end if;
end $$;

revoke all on function public.paidspan_score_pooled(text) from public, anon, authenticated;
revoke all on function public.paidspan_score_catalog_pooled() from public, anon, authenticated;
revoke all on function public.search_paidspan_companies_pooled(text) from public, anon, authenticated;
grant execute on function public.paidspan_score_pooled(text) to service_role;
grant execute on function public.paidspan_score_catalog_pooled() to service_role;
grant execute on function public.search_paidspan_companies_pooled(text) to service_role;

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
begin
  if not private.paidspan_pooling_enabled() then
    return;
  end if;
  return query
  select pooled.company_key,
         pooled.display_name,
         pooled.enough_data,
         pooled.avg_days_to_pay,
         pooled.paid_within_30_pct,
         pooled.paid_within_60_pct,
         pooled.paid_within_90_pct,
         pooled.unpaid_past_90_pct,
         pooled.sample_bucket,
         pooled.paid_sample_bucket
  from public.paidspan_score_pooled(p_company_key) as pooled;
end;
$$;

comment on function public.paidspan_score(text) is
  'Combined figures only when private.paidspan_launch.pooling_enabled is true. Otherwise returns no row and does not read jobs.';

revoke all on function public.paidspan_score(text) from public, anon, authenticated;
grant execute on function public.paidspan_score(text) to service_role;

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
  if not private.paidspan_pooling_enabled() then
    return;
  end if;
  return query
  select pooled.company_key,
         pooled.display_name,
         pooled.enough_data,
         pooled.avg_days_to_pay,
         pooled.paid_within_30_pct,
         pooled.paid_within_60_pct,
         pooled.paid_within_90_pct,
         pooled.unpaid_past_90_pct,
         pooled.sample_bucket,
         pooled.paid_sample_bucket
  from public.paidspan_score_catalog_pooled() as pooled;
end;
$$;

comment on function public.paidspan_score_catalog() is
  'Published companies only when pooling is enabled. Otherwise returns no row.';

revoke all on function public.paidspan_score_catalog() from public, anon, authenticated;
grant execute on function public.paidspan_score_catalog() to service_role;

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
begin
  if not private.paidspan_pooling_enabled() then
    return;
  end if;
  return query
  select pooled.company_key, pooled.display_name
  from public.search_paidspan_companies_pooled(p_query) as pooled;
end;
$$;

comment on function public.search_paidspan_companies(text) is
  'Published name search only when pooling is enabled. Otherwise returns no row.';

revoke all on function public.search_paidspan_companies(text) from public, anon, authenticated;
grant execute on function public.search_paidspan_companies(text) to service_role;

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
  'Combined figures. Empty while pooling_enabled is false, because paidspan_score_catalog returns no row.';

revoke all on table public.paidspan_company_scores from public, anon, authenticated;
grant select on table public.paidspan_company_scores to service_role;

-- Company responses are not part of personal-only mode. 20261204 grants this
-- function to anon and authenticated; this revoke is what launch v1 enforces.
-- Re-running 20261204 also revokes it while pooling_enabled is false.
revoke all on function public.submit_paidspan_response(text, text, text) from public, anon, authenticated;
grant execute on function public.submit_paidspan_response(text, text, text) to service_role;
