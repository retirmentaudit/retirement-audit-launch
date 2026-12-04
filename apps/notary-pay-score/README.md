# Notary Pay Score

Streamlit entrypoint: `apps/notary-pay-score/app.py`. A free log for loan-signing notaries, plus anonymous figures for how long a company takes to pay. The migration in this repo is not applied by this change. Nothing here is deployed.

The visible name is a working title. Candidate brands are listed on the pull request. This folder stays `apps/notary-pay-score`.

## What a notary can do

- Sign in with email and password (Supabase Auth, the same pattern as the other apps in this repo).
- Add, edit, and delete signing jobs: company, job date, fee, and the date paid. There is no comment, review, or rating field.
- See their own outstanding fees and their own average days to payment for each company.
- Look up a company. The page shows a figure only when the pooled sample clears the gates below. Otherwise it says **Not enough data yet**.
- Turn pooling on. It is off until they do. Turning it off removes their jobs from the figures and leaves the private log in place.
- A company can submit a correction request. The message is stored for a person to review. It is not posted on the lookup. The steps are in [ADMIN_REVIEW.md](ADMIN_REVIEW.md).

Each saved job requires the attestation: "I attest that this entry is accurate and from my own signing job."

## What the lookup shows

Only these computed figures, and only together:

- Reported average days to payment (paid jobs only), rounded to the nearest 5 days
- Share of pooled jobs paid within 30, 60, and 90 days, each rounded to the nearest 5 percentage points
- Share still unpaid after 90 days, rounded the same way
- A sample range such as `5-9`, not an exact count

No notary name, email, fee, single job, or exact date is returned. A company name that only one notary has typed is not suggested to anyone else. Suggestions are published companies plus the signed-in notary's own names.

Gates, also enforced in `public.company_pay_score`:

| Gate | Value |
| --- | --- |
| Minimum pooled jobs | 5 |
| Minimum distinct notaries | 3 |
| One notary's share | withheld when it is more than half the jobs |

The constants live in `thresholds.py`. The migration repeats them. `tests/test_migration.py` fails if they drift.

Company names are matched without regard to capital letters, punctuation, or a trailing legal ending such as LLC or Inc. `Acme Signing, LLC` and `ACME SIGNING INC.` are one company.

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

Do not put the Supabase service-role key in Streamlit secrets. The app does not read it.

The migration is not applied automatically. After review, run [`supabase/migrations/20261203_notary_pay_score.sql`](../../supabase/migrations/20261203_notary_pay_score.sql) in the Supabase SQL editor. It does not change the other apps' tables.

Direct reads of `notary_pay_jobs` and `notary_pay_profiles` are limited to `auth.uid()`. `notary_pay_responses` has no select grant for `anon` or `authenticated`. Combined figures come from `public.company_pay_score`, `public.company_pay_score_catalog`, and the security-invoker view `public.notary_pay_company_scores`.

## Tests and local demo

```bash
python3 -m pytest tests
NOTARY_PAY_SCORE_LOCAL_DEMO=1 streamlit run app.py
```

`NOTARY_PAY_SCORE_LOCAL_DEMO` is the same kind of switch as `DEALER_FEE_AUDIT_LOCAL_DEMO` on Dealer Fee Check. Do not set it on Streamlit Cloud. It is ignored when `STRIPE_SECRET_KEY` is a live key, and the in-memory data is used only when the URL is the local placeholder (no real Supabase project).

Sample companies are fictional. The signed-in demo notary is opted out, so their jobs are not in the figures.

- `/?view=jobs` — private log, outstanding total, own averages
- `/?view=lookup&company=Northstar%20Closing%20Desk` — a published figure
- `/?view=lookup&company=Birch%20Lane%20Signings` — below the threshold
- `/?view=pooling` — pooling off, with the explanation
- `/?view=response` — company response form
- `/?view=terms`, `/?view=privacy`, `/?view=method`
- `/?demo_login=0` — signed out, so the email form is on screen

## Before this is used for real

The terms and privacy policy are drafts. `[LEGAL ENTITY NAME, LLC]`, `[ADDRESS]`, `[CONTACT EMAIL]`, `[DATE]`, `[STATE]`, and `[EMAIL]` are placeholders, same as the other apps. A lawyer has to fill them in. Open questions for that review are listed on the pull request.
