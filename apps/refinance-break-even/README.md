# Refinance Break-Even

Streamlit entrypoint: `apps/refinance-break-even/app.py`. The migration in this repo is not applied by this change.

Type the payoff balance, the rate, the payments still left, a new rate and term, and the closing costs a refinance would cause. The worksheet compares keeping the current fixed-rate loan with replacing it.

- **Free:** the new principal-and-interest payment, the simple break-even (cash at closing divided by the payment difference), and whether you are ahead or behind after the years you expect to keep the loan. Ahead means cash already paid plus the balance still owed.
- **Paid, one-time $19:** both loans side by side, a year-by-year snapshot, every month, the same costs a quarter or half point away and at 15 and 30 years, a CSV, and a PDF.

Interest is APR divided by 12, rounded to the cent. Taxes, insurance, and mortgage insurance are not in the payment. A lower payment can still leave you behind when the new loan runs longer. The app does not take an application, lock a rate, or collect a loan number.

## Secrets

| Name | Required to boot | Used for |
| --- | --- | --- |
| `SUPABASE_URL` | yes | Login, `refinance_scenarios`, `unlocks` |
| `SUPABASE_KEY` | yes | Anon key, used with the signed-in user's session |
| `STRIPE_SECRET_KEY` | yes | Creating the Checkout Session and confirming the return. Test mode until Jacob says otherwise. |
| `APP_URL` | yes | Checkout success and cancel URLs |
| `STRIPE_PRICE_ID_REFINANCE` | no | The $19 one-time Price ID. Checkout stays closed until set. |
| `REFINANCE_UNLOCK_RECORD_TOKEN` | no | Matches the SHA-256 digest in `private.refinance_unlock_gate`. Without it a paid return can't be recorded. |

It does not read `STRIPE_PRICE_ID_ONETIME`, `STRIPE_PRICE_ID_LOANAUDIT`, `STRIPE_PRICE_ID_DEALERFEE`, `STRIPE_PRICE_ID_PAYOFF`, `STRIPE_PRICE_ID_RENTORBUY`, `STRIPE_PRICE_ID_LEASEORBUY`, `UNLOCK_RECORD_TOKEN`, `DEALERFEE_UNLOCK_RECORD_TOKEN`, or `LEASEORBUY_UNLOCK_RECORD_TOKEN`. No ad pixels.

## What Jacob configures

Do not commit secret values. This app does not create Stripe products or prices.

1. In Stripe **test mode**, create a one-time Price for **$19** (not a recurring price) on a product such as "Refinance Break-Even — Full Report". Copy the Price ID (`price_...`).
2. Set `STRIPE_PRICE_ID_REFINANCE` to that Price ID in this app's Streamlit secrets.
3. After review, run [`supabase/migrations/20261201_refinance_break_even.sql`](../../supabase/migrations/20261201_refinance_break_even.sql) in the Supabase SQL editor. It is not applied automatically. It adds `public.refinance_scenarios`, `private.refinance_unlock_gate`, `public.record_refinance_unlock`, and `public.delete_my_refinance_unlock`. It reuses `public.unlocks` with product `refinance_break_even`.
4. Choose a long random string (at least 16 characters). Put it in `REFINANCE_UNLOCK_RECORD_TOKEN`. Store only its SHA-256 digest:

```sql
insert into private.refinance_unlock_gate (id, token_sha256)
values (
  1,
  encode(extensions.digest(convert_to('PASTE_REFINANCE_UNLOCK_RECORD_TOKEN', 'utf8'), 'sha256'), 'hex')
)
on conflict (id) do update set token_sha256 = excluded.token_sha256;
```

5. Set `APP_URL` to this app's public URL with no trailing path, once a host is chosen. Do not deploy until Jacob approves.

No service-role key is used. The anon key plus the signed-in user's session calls `record_refinance_unlock` only after the app has retrieved a paid Checkout Session for this Price ID.

## Tests and local demo

```bash
python3 -m pytest tests
REFINANCE_LOCAL_DEMO=1 streamlit run app.py
```

Don't set `REFINANCE_LOCAL_DEMO` on Streamlit Cloud. It is ignored when the Stripe secret is a live key.

- `/?demo_sample=1` — free preview for a $320,000 balance at 7.25% with 26 years left, against 6.125% for 30 years and $5,800 of closing costs paid in cash
- `/?demo_sample=1&demo_login=1&demo_terms=1` — paywall with the checkout button (does not contact Stripe)
- `/?demo_sample=1&demo_user=paid` — full report
- `/?demo_sample=1&demo_missing_price=1` — setup error for the missing price id
- `/?view=method`, `/?view=disclaimer`, `/?view=terms`, `/?view=privacy`
