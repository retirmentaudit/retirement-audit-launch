# Freelance Rate Check

Streamlit entrypoint: `apps/freelance-rate-check/app.py`. The migration in this repo is not applied by this change.

Type a gross salary, billable hours and weeks, health premiums on both sides, other costs, and an income-tax set-aside percent you choose. The worksheet finds the smallest hourly rate, in cents, whose leftover is at least the salary's leftover.

Employee Social Security is 6.2% of salary up to the wage base. Employee Medicare is 1.45% of the whole salary. The set-aside percent is applied to the full salary. Employee FICA is not deducted first. Freelance profit is billings minus business expenses minus the health premium you would pay yourself. Self-employment tax is 12.4% and 2.9% after multiplying profit by 92.35%, and Social Security stops at the same wage base. Half of that self-employment tax is subtracted before your percent. The default wage base is **$184,500**, the 2026 figure published by the Social Security Administration. You can change it. Additional Medicare tax, state tax, the standard deduction, credits, and the qualified business income deduction are not included.

The sample replaces a $90,000 salary at a 22% set-aside, with $1,800 of employee health, $2,400 of other job costs, $6,600 of self-paid health, and $3,600 of other expenses. Billable time is 22 hours a week for 44 weeks (968 hours). A rate of $75 is typed as the rate already charged.

- The salary leftover is **$59,115.00** (Social Security $5,580, Medicare $1,305, set-aside $19,800).
- The matching rate is **$103.88** an hour. Billings are $100,555.84. The leftover is $59,115.04, one cent of rate above the salary.
- At $75 an hour the leftover is **$40,825.01**, which is **$18,289.99** less than the salary.
- Four fewer billable hours a week (18) raises the rate to **$126.97**.

A lower set-aside percent raises the salary leftover, so the matching rate can go up. The same percent is used on both sides.

- **Free:** the hourly rate, the salary leftover, annual billings, and how a rate you already charge compares.
- **Paid, one-time $15:** both sides line by line, an even monthly and quarterly split of this worksheet's set-aside (not an IRS voucher), the rate with fewer hours, fewer weeks, higher expenses, or a 12% or 32% set-aside, a CSV, and a PDF.

The app does not prepare a tax return and does not say what to charge. It does not ask for a Social Security number, an EIN, or a client name.

## Secrets

| Name | Required to boot | Used for |
| --- | --- | --- |
| `SUPABASE_URL` | yes | Login, `freelance_rate_scenarios`, `unlocks` |
| `SUPABASE_KEY` | yes | Anon key, used with the signed-in user's session |
| `STRIPE_SECRET_KEY` | yes | Creating the Checkout Session and confirming the return. Test mode until Jacob says otherwise. |
| `APP_URL` | yes | Checkout success and cancel URLs |
| `STRIPE_PRICE_ID_FREELANCE` | no | The $15 one-time Price ID. Checkout stays closed until set. |
| `FREELANCE_UNLOCK_RECORD_TOKEN` | no | Matches the SHA-256 digest in `private.freelance_rate_unlock_gate`. Without it a paid return can't be recorded. |

It does not read `STRIPE_PRICE_ID_ONETIME`, `STRIPE_PRICE_ID_LOANAUDIT`, `STRIPE_PRICE_ID_DEALERFEE`, `STRIPE_PRICE_ID_PAYOFF`, `STRIPE_PRICE_ID_RENTORBUY`, `STRIPE_PRICE_ID_REFINANCE`, `STRIPE_PRICE_ID_LEASEORBUY`, `STRIPE_PRICE_ID_JOBOFFER`, `UNLOCK_RECORD_TOKEN`, `DEALERFEE_UNLOCK_RECORD_TOKEN`, `REFINANCE_UNLOCK_RECORD_TOKEN`, or `JOBOFFER_UNLOCK_RECORD_TOKEN`. No ad pixels.

## What Jacob configures

Do not commit secret values. This app does not create Stripe products or prices.

1. In Stripe **test mode**, create a one-time Price for **$15** (not a recurring price) on a product such as "Freelance Rate Check — Full Report". Copy the Price ID (`price_...`).
2. Set `STRIPE_PRICE_ID_FREELANCE` to that Price ID in this app's Streamlit secrets.
3. After review, run [`supabase/migrations/20261202_freelance_rate_check.sql`](../../supabase/migrations/20261202_freelance_rate_check.sql) in the Supabase SQL editor. It is not applied automatically. It adds `public.freelance_rate_scenarios`, `private.freelance_rate_unlock_gate`, `public.record_freelance_rate_unlock`, and `public.delete_my_freelance_rate_unlock`. It reuses `public.unlocks` with product `freelance_rate_check`.
4. Choose a long random string (at least 16 characters). Put it in `FREELANCE_UNLOCK_RECORD_TOKEN`. Store only its SHA-256 digest:

```sql
insert into private.freelance_rate_unlock_gate (id, token_sha256)
values (
  1,
  encode(extensions.digest(convert_to('PASTE_FREELANCE_UNLOCK_RECORD_TOKEN', 'utf8'), 'sha256'), 'hex')
)
on conflict (id) do update set token_sha256 = excluded.token_sha256;
```

5. Set `APP_URL` to this app's public URL with no trailing path, once a host is chosen. Do not deploy until Jacob approves.

No service-role key is used. The anon key plus the signed-in user's session calls `record_freelance_rate_unlock` only after the app has retrieved a paid Checkout Session for this Price ID.

## Tests and local demo

```bash
python3 -m pytest tests
FREELANCE_RATE_LOCAL_DEMO=1 streamlit run app.py
```

Don't set `FREELANCE_RATE_LOCAL_DEMO` on Streamlit Cloud. It is ignored when the Stripe secret is a live key.

- `/?demo_sample=1` — free preview for the $90,000 sample above
- `/?demo_sample=1&demo_login=1&demo_terms=1` — paywall with the checkout button (does not contact Stripe)
- `/?demo_sample=1&demo_user=paid` — full report
- `/?demo_sample=1&demo_missing_price=1` — setup error for the missing price id
- `/?view=method`, `/?view=disclaimer`, `/?view=terms`, `/?view=privacy`
