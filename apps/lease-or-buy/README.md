# Lease or Buy Check

Streamlit entrypoint: `apps/lease-or-buy/app.py`. The migration in this repo is not applied by this change.

Type an MSRP, a selling price, a lease residual, and the loan terms. The worksheet compares the cost of leasing with the cost of financing the same car over the lease term, assuming the financed car is sold at the end.

- **Free:** both monthly payments, and which path costs less over the term once that sale is counted.
- **Paid, one-time $15:** the lease payment split into depreciation, rent charge, and tax, cash due at signing, mileage, equity, depreciation and mileage what-ifs, the loan's month-by-month rows for the comparison, a CSV, and a PDF.

The rent charge uses APR percent divided by 2,400. That is an industry shortcut, not a legal APR. Tax is the percent you type, not a figure for a tax return. The app does not send a credit application or collect a VIN. It is not a dealer-fee audit and it is not a payoff planner.

## Secrets

| Name | Required to boot | Used for |
| --- | --- | --- |
| `SUPABASE_URL` | yes | Login, `lease_comparisons`, `unlocks` |
| `SUPABASE_KEY` | yes | Anon key, used with the signed-in user's session |
| `STRIPE_SECRET_KEY` | yes | Creating the Checkout Session and confirming the return. Test mode until Jacob says otherwise. |
| `APP_URL` | yes | Checkout success and cancel URLs |
| `STRIPE_PRICE_ID_LEASEORBUY` | no | The $15 one-time Price ID. Checkout stays closed until set. |
| `LEASEORBUY_UNLOCK_RECORD_TOKEN` | no | Matches the SHA-256 digest in `private.lease_or_buy_unlock_gate`. Without it a paid return can't be recorded. |

It does not read `STRIPE_PRICE_ID_ONETIME`, `STRIPE_PRICE_ID_LOANAUDIT`, `STRIPE_PRICE_ID_DEALERFEE`, `STRIPE_PRICE_ID_PAYOFF`, `STRIPE_PRICE_ID_RENTORBUY`, `STRIPE_PRICE_ID_REFINANCE`, `UNLOCK_RECORD_TOKEN`, `DEALERFEE_UNLOCK_RECORD_TOKEN`, or `REFINANCE_UNLOCK_RECORD_TOKEN`. No ad pixels.

## What Jacob configures

Do not commit secret values. This app does not create Stripe products or prices.

1. In Stripe **test mode**, create a one-time Price for **$15** (not a recurring price) on a product such as "Lease or Buy Check — Full Breakdown". Copy the Price ID (`price_...`).
2. Set `STRIPE_PRICE_ID_LEASEORBUY` to that Price ID in this app's Streamlit secrets.
3. After review, run [`supabase/migrations/20261201_lease_or_buy.sql`](../../supabase/migrations/20261201_lease_or_buy.sql) in the Supabase SQL editor. It is not applied automatically. It adds `public.lease_comparisons`, `private.lease_or_buy_unlock_gate`, `public.record_lease_or_buy_unlock`, and `public.delete_my_lease_or_buy_unlock`. It reuses `public.unlocks` with product `lease_or_buy`.
4. Choose a long random string (at least 16 characters). Put it in `LEASEORBUY_UNLOCK_RECORD_TOKEN`. Store only its SHA-256 digest:

```sql
insert into private.lease_or_buy_unlock_gate (id, token_sha256)
values (
  1,
  encode(extensions.digest(convert_to('PASTE_LEASEORBUY_UNLOCK_RECORD_TOKEN', 'utf8'), 'sha256'), 'hex')
)
on conflict (id) do update set token_sha256 = excluded.token_sha256;
```

5. Set `APP_URL` to this app's public URL with no trailing path, once a host is chosen. Do not deploy until Jacob approves.

No service-role key is used. The anon key plus the signed-in user's session calls `record_lease_or_buy_unlock` only after the app has retrieved a paid Checkout Session for this Price ID.

## Tests and local demo

```bash
python3 -m pytest tests
LEASE_OR_BUY_LOCAL_DEMO=1 streamlit run app.py
```

Don't set `LEASE_OR_BUY_LOCAL_DEMO` on Streamlit Cloud. It is ignored when the Stripe secret is a live key.

- `/?demo_sample=1` — free preview for a $33,000 selling price on a $35,000 MSRP, 36 months, 55% residual
- `/?demo_sample=1&demo_login=1&demo_terms=1` — paywall with the checkout button (does not contact Stripe)
- `/?demo_sample=1&demo_user=paid` — full breakdown
- `/?demo_sample=1&demo_missing_price=1` — setup error for the missing price id
- `/?view=method`, `/?view=disclaimer`, `/?view=terms`, `/?view=privacy`
