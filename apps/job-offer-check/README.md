# Job Offer Check

Streamlit entrypoint: `apps/job-offer-check/app.py`. The migration in this repo is not applied by this change.

Type two offers: base salary, a bonus percent, a retirement-match rate and cap, other employer cash, the health premium you pay, commute days and a daily cost, hours, a signing bonus, and a raise you want to assume. The worksheet adds those dollars. It does not estimate income tax.

Counted pay is salary + bonus + match + other employer cash + a signing bonus you would keep, minus health premiums and commute. Paycheck dollars on the paid report leave the match and the other employer cash out, so the match is not shown as money in a paycheck. The match assumes you contribute at least the cap you typed. It is employer cash for that year, not an investment return. A signing bonus is counted only in year 1, and only when the stay covers the months required to keep it.

The sample is a current role at $92,000 with a 5% bonus and a dollar-for-dollar match up to 4%, against a new offer at $105,000 with a 10% bonus, a 50% match up to 6%, $1,200 of other employer cash, and an $8,000 signing bonus kept after 12 months. Both raises are 3%. The stay is 3 years.

- Year 1 counted pay is **$93,440.00** and **$123,602.00**. The new offer is ahead by **$30,162.00** in year 1.
- Hourly, salary plus bonus only, is **$47.92** and **$53.47**. The match is not in that figure.
- Over 3 years the new offer counts **$76,155.84** more. Leaving the signing bonus out cuts that gap by $8,000, to $68,155.84.

- **Free:** both year-1 totals, the hourly figures, who is ahead in year 1, and the gap over the stay you typed.
- **Paid, one-time $19:** every year for both offers, paycheck dollars kept apart from the match, what changes if the bonus, the match, the raise, or the signing bonus is left out, the same offers over 1 year and over 5 years, a CSV, and a PDF.

The app does not tell you which offer to accept. It does not ask for an employer name, a Social Security number, or an address.

## Secrets

| Name | Required to boot | Used for |
| --- | --- | --- |
| `SUPABASE_URL` | yes | Login, `job_offer_comparisons`, `unlocks` |
| `SUPABASE_KEY` | yes | Anon key, used with the signed-in user's session |
| `STRIPE_SECRET_KEY` | yes | Creating the Checkout Session and confirming the return. Test mode until Jacob says otherwise. |
| `APP_URL` | yes | Checkout success and cancel URLs |
| `STRIPE_PRICE_ID_JOBOFFER` | no | The $19 one-time Price ID. Checkout stays closed until set. |
| `JOBOFFER_UNLOCK_RECORD_TOKEN` | no | Matches the SHA-256 digest in `private.job_offer_unlock_gate`. Without it a paid return can't be recorded. |

It does not read `STRIPE_PRICE_ID_ONETIME`, `STRIPE_PRICE_ID_LOANAUDIT`, `STRIPE_PRICE_ID_DEALERFEE`, `STRIPE_PRICE_ID_PAYOFF`, `STRIPE_PRICE_ID_RENTORBUY`, `STRIPE_PRICE_ID_REFINANCE`, `STRIPE_PRICE_ID_LEASEORBUY`, `STRIPE_PRICE_ID_FREELANCE`, `UNLOCK_RECORD_TOKEN`, `DEALERFEE_UNLOCK_RECORD_TOKEN`, `REFINANCE_UNLOCK_RECORD_TOKEN`, or `FREELANCE_UNLOCK_RECORD_TOKEN`. No ad pixels.

## What Jacob configures

Do not commit secret values. This app does not create Stripe products or prices.

1. In Stripe **test mode**, create a one-time Price for **$19** (not a recurring price) on a product such as "Job Offer Check — Full Report". Copy the Price ID (`price_...`).
2. Set `STRIPE_PRICE_ID_JOBOFFER` to that Price ID in this app's Streamlit secrets.
3. After review, run [`supabase/migrations/20261202_job_offer_check.sql`](../../supabase/migrations/20261202_job_offer_check.sql) in the Supabase SQL editor. It is not applied automatically. It adds `public.job_offer_comparisons`, `private.job_offer_unlock_gate`, `public.record_job_offer_unlock`, and `public.delete_my_job_offer_unlock`. It reuses `public.unlocks` with product `job_offer_check`.
4. Choose a long random string (at least 16 characters). Put it in `JOBOFFER_UNLOCK_RECORD_TOKEN`. Store only its SHA-256 digest:

```sql
insert into private.job_offer_unlock_gate (id, token_sha256)
values (
  1,
  encode(extensions.digest(convert_to('PASTE_JOBOFFER_UNLOCK_RECORD_TOKEN', 'utf8'), 'sha256'), 'hex')
)
on conflict (id) do update set token_sha256 = excluded.token_sha256;
```

5. Set `APP_URL` to this app's public URL with no trailing path, once a host is chosen. Do not deploy until Jacob approves.

No service-role key is used. The anon key plus the signed-in user's session calls `record_job_offer_unlock` only after the app has retrieved a paid Checkout Session for this Price ID.

## Tests and local demo

```bash
python3 -m pytest tests
JOB_OFFER_LOCAL_DEMO=1 streamlit run app.py
```

Don't set `JOB_OFFER_LOCAL_DEMO` on Streamlit Cloud. It is ignored when the Stripe secret is a live key.

- `/?demo_sample=1` — free preview for the sample offers above
- `/?demo_sample=1&demo_login=1&demo_terms=1` — paywall with the checkout button (does not contact Stripe)
- `/?demo_sample=1&demo_user=paid` — full report
- `/?demo_sample=1&demo_missing_price=1` — setup error for the missing price id
- `/?view=method`, `/?view=disclaimer`, `/?view=terms`, `/?view=privacy`
