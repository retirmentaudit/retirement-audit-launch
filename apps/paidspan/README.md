# Paidspan (working name)

Streamlit entrypoint: `apps/paidspan/app.py`. A free log for loan-signing notaries. Launch v1 shows company scores computed only from the signed-in notary's own jobs. Nothing is combined or shared. The migrations in this repo are not applied by this change. Nothing here is deployed.

The visible name is a working title. The folder stays `apps/paidspan`. A registered mark, Reg. 7430138, is why that older title is not used.

## What a notary can do

- Sign in with email and password (Supabase Auth, the same pattern as the other apps in this repo).
- Add, edit, and delete signing jobs: company, job date, fee, and the date paid. There is no comment, review, or rating field.
- See their own outstanding fees and their own average days to payment for each company.
- Open **My company scores** after signing in. Pick a company from your own log. The page is labeled **Based only on your own logged jobs.**
- Pooling and the company response form are hidden. `POOLING_ENABLED` in `pooling.py` is false. The pooled functions stay in the database behind that flag.

Each saved job requires the attestation: "I attest that this entry is accurate and from my own signing job."

## What My company scores shows

Only the signed-in notary's own jobs for the company they pick:

- Average days to payment (paid jobs only)
- Share of their jobs paid within 30, 60, and 90 days
- Share still unpaid after 90 days
- Their job count

No other notary's jobs are included. A company they have not logged has no score.

## Pooled figures, switched off

`POOLING_ENABLED` is false. [`supabase/migrations/20261205_paidspan_personal_only.sql`](../../supabase/migrations/20261205_paidspan_personal_only.sql) renames the combined-figure functions and revokes them from `authenticated`. The wrappers return no row, and they do not read `paidspan_jobs`, while `private.paidspan_launch.pooling_enabled` is false. That file is not applied by this change. Run it in the SQL editor after `20261204_paidspan.sql` when these apps go live. Do not grant the `*_pooled` functions to `authenticated`.

The pooled publication rules stay in `20261204_paidspan.sql` and in `engine.score_company` so a later lawyer review can turn them on. They are not what the page shows now.

Only these computed figures, and only together, if pooling is later enabled:

- Average days to payment (paid jobs only), rounded to the nearest 5 days, with the paid count as a range
- Share of pooled jobs paid within 30, 60, and 90 days, each rounded to the nearest 5 percentage points. Recent unpaid jobs are in the denominator, so they pull these percentages down.
- Share still unpaid after 90 days, rounded the same way
- A sample range such as `10-24`, not an exact count

No notary name, email, fee, single job, or exact date is returned. A company name that only one notary has typed is not suggested to anyone else. Suggestions are published companies plus the signed-in notary's own names.

Gates, also enforced in `public.paidspan_score`:

| Gate | Value |
| --- | --- |
| Minimum pooled jobs | 10, from the last 24 months |
| Minimum distinct notaries | 5 |
| Minimum paid jobs | 3, or the figure stays hidden |
| One notary's share | withheld when one notary is more than 25% |

The constants live in `thresholds.py`. The migration repeats them. `tests/test_migration.py` fails if they drift.

Company names are matched without regard to capital letters or punctuation. A trailing LLC or Inc. stays in the stored key, so `Acme Signing, LLC` and `ACME SIGNING INC.` are not the same company. Search suggestions may still offer a similar name with the ending ignored. Names are limited to 60 characters and plain company-name characters. The same notary cannot log the same company, date, and fee twice.

## Price

This version is free. `billing.py` holds the placeholder for a later annual plan at **$29.99/yr** (`PLAN_PRICE_CENTS = 2999`, secret name `STRIPE_PRICE_ID_NOTARYPAY`). `CHARGE_FLOW_ENABLED` is false, and `start_annual_checkout` always refuses. The app does not import Stripe and does not create a Checkout Session. The home page shows the plan button disabled.

## Secrets

| Name | Required to boot | Used for |
| --- | --- | --- |
| `SUPABASE_URL` | yes | Login, jobs, profiles |
| `SUPABASE_KEY` | yes | Anon key, used with the signed-in user's session |
| `APP_URL` | yes | The public URL of this app, with no trailing path |
| `STRIPE_SECRET_KEY` | no | Unused. If it is set to a live key, local demo mode stays off. |
| `STRIPE_PRICE_ID_NOTARYPAY` | no | Unused until a charge flow exists. |
| `PAIDSPAN_HASH_PEPPER` | before real use | HMAC key for IP and email rate-limit hashes. At least 16 characters. Never commit it. |

Set the same pepper in Postgres before the app records attempts. The migration does not contain the secret:

```sql
alter database postgres set paidspan.hash_pepper = '<the PAIDSPAN_HASH_PEPPER value>';
```

`record_paidspan_attempt` hashes the IP and email in the database. It does not accept a precomputed digest, and it does not fall back to a plain SHA-256. `anon` can still call it, because the signup form and the company form run before a session exists.

Do not put the Supabase service-role key in Streamlit secrets. The app does not read it.

The migrations are not applied automatically. After review, run [`supabase/migrations/20261204_paidspan.sql`](../../supabase/migrations/20261204_paidspan.sql) and then [`supabase/migrations/20261205_paidspan_personal_only.sql`](../../supabase/migrations/20261205_paidspan_personal_only.sql) in the Supabase SQL editor.

**Re-run order.** Both files are safe to run more than once. If `20261204` is run again after `20261205`, it must not leave combined-figure or company-response execute granted to `anon` or `authenticated`. The end of `20261204` revokes those grants while `private.paidspan_launch.pooling_enabled` is false, and the score functions return immediately in that state. Run `20261205` again after any re-run of `20261204` so the wrapper functions are put back in front of the pooled bodies. Do not grant the `*_pooled` functions to `authenticated`. It does not change the other apps' tables. The signup trigger returns immediately unless the new user's metadata has `app` = `paidspan` and a terms version, so Retirement Audit, Student Loan, and Dealer Fee Check signups are left alone. The 50-accounts-a-day cap counts `paidspan_signups` only. An unconfirmed Paidspan reservation is deleted after one hour. A confirmed signup row stays.

Turn on email confirmation in the Supabase Auth settings before anyone uses this app. With confirmation on, Supabase does not issue a usable session until the person confirms the email. The database also refuses job writes and company figures when `email_confirmed_at` is empty, so a shared project cannot bypass that rule.

Enable the `pg_cron` extension in the Supabase dashboard (Database → Extensions) before running the migration. The migration creates the extension if it is missing and schedules a daily cleanup. If the extension cannot be created, the migration stops with an error instead of skipping the schedule.

Direct reads of `paidspan_jobs` and `paidspan_profiles` are limited to `auth.uid()`. `paidspan_responses` has no select grant for `anon` or `authenticated`. While launch v1 is personal-only, `authenticated` also cannot execute `paidspan_score`, `paidspan_score_catalog`, or `search_paidspan_companies`, and cannot select `paidspan_company_scores`.

## Tests and local demo

```bash
python3 -m pytest tests
PAIDSPAN_LOCAL_DEMO=1 streamlit run app.py
```

`PAIDSPAN_LOCAL_DEMO` is the same kind of switch as `DEALER_FEE_AUDIT_LOCAL_DEMO` on Dealer Fee Check. Do not set it on Streamlit Cloud. It is ignored when `STRIPE_SECRET_KEY` is a live key, and the in-memory data is used only when the URL is the local placeholder (no real Supabase project).

Sample companies are fictional. The signed-in demo notary sees only their own five jobs. Other notaries' rows stay in the demo database and are not shown.

- `/?view=jobs` — private log, outstanding total, own averages
- `/?view=lookup&company=Northstar%20Closing%20Desk` — that notary's own Northstar score
- `/?view=terms`, `/?view=privacy`, `/?view=method`
- `/?demo_login=0` — signed out, so the email form is on screen

## Before this is used for real

The terms and privacy policy are drafts effective December 3, 2026. Contact email is retirementaudit@gmail.com. Arbitration is AAA under its Consumer Arbitration Rules, with a small-claims carve-out. Governing law is South Carolina. Claims that are not subject to arbitration are brought in the courts located in York County, South Carolina. These placeholders are still open: `[LEGAL ENTITY NAME, LLC]` and `[BUSINESS ADDRESS]`.
