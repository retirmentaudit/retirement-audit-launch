# Debt Payoff Planner

Streamlit entrypoint: `apps/debt-payoff-planner/app.py`. The migration in this repo is not applied by this change.

Type a nickname, balance, APR, and statement minimum for up to six balances, plus an optional extra amount. The worksheet compares three paths: minimum only (no rollover), avalanche (extra dollars to the highest APR), and snowball (extra dollars to the smallest balance).

- **Free:** which rollover path charges less interest, how many months it takes, the interest difference versus minimum only, a chart of interest by path, and the first month of the lower-interest path.
- **Paid, one-time $12:** every path's payoff month and order, the month-by-month schedule, the same path at $50, $100, and $200 more extra, a CSV, and a PDF.

Interest is APR divided by 12, rounded to the cent once a month. A creditor that uses a daily rate will not match to the cent. The app does not contact creditors, dispute a credit report, or collect card numbers.

## Secrets

| Name | Required to boot | Used for |
| --- | --- | --- |
| `SUPABASE_URL` | yes | Login, `payoff_plans`, `unlocks` |
| `SUPABASE_KEY` | yes | Anon key, used with the signed-in user's session |
| `STRIPE_SECRET_KEY` | yes | Creating the Checkout Session and confirming the return. Test mode until Jacob says otherwise. |
| `APP_URL` | yes | Checkout success and cancel URLs |
| `STRIPE_PRICE_ID_PAYOFF` | no | The $12 one-time Price ID. Checkout stays closed until set. |
| `PAYOFF_UNLOCK_RECORD_TOKEN` | no | Matches the SHA-256 digest in `private.debt_payoff_unlock_gate`. Without it a paid return can't be recorded. |

It does not read `STRIPE_PRICE_ID_ONETIME`, `STRIPE_PRICE_ID_LOANAUDIT`, `STRIPE_PRICE_ID_DEALERFEE`, `STRIPE_PRICE_ID_RENTORBUY`, `UNLOCK_RECORD_TOKEN`, or `DEALERFEE_UNLOCK_RECORD_TOKEN`. No ad pixels.

## What Jacob configures

Do not commit secret values. This app does not create Stripe products or prices.

1. In Stripe **test mode**, create a one-time Price for **$12** (not a recurring price) on a product such as "Debt Payoff Planner — Full Schedule". Copy the Price ID (`price_...`).
2. Set `STRIPE_PRICE_ID_PAYOFF` to that Price ID in this app's Streamlit secrets.
3. After review, run [`supabase/migrations/20261130_debt_payoff_planner.sql`](../../supabase/migrations/20261130_debt_payoff_planner.sql) in the Supabase SQL editor. It is not applied automatically. It adds `public.payoff_plans`, `private.debt_payoff_unlock_gate`, `public.record_debt_payoff_unlock`, and `public.delete_my_debt_payoff_unlock`. It reuses `public.unlocks` with product `debt_payoff_planner`.
4. Choose a long random string (at least 16 characters). Put it in `PAYOFF_UNLOCK_RECORD_TOKEN`. Store only its SHA-256 digest:

```sql
insert into private.debt_payoff_unlock_gate (id, token_sha256)
values (
  1,
  encode(extensions.digest(convert_to('PASTE_PAYOFF_UNLOCK_RECORD_TOKEN', 'utf8'), 'sha256'), 'hex')
)
on conflict (id) do update set token_sha256 = excluded.token_sha256;
```

5. Set `APP_URL` to this app's public URL with no trailing path, once a host is chosen. Do not deploy until Jacob approves.

No service-role key is used. The anon key plus the signed-in user's session calls `record_debt_payoff_unlock` only after the app has retrieved a paid Checkout Session for this Price ID.

## Tests and local demo

```bash
python3 -m pytest tests
DEBT_PAYOFF_LOCAL_DEMO=1 streamlit run app.py
```

Don't set `DEBT_PAYOFF_LOCAL_DEMO` on Streamlit Cloud. It is ignored when the Stripe secret is a live key.

- `/?demo_sample=1` — free preview for three sample balances and $150 extra
- `/?demo_sample=1&demo_login=1&demo_terms=1` — paywall with the checkout button (does not contact Stripe)
- `/?demo_sample=1&demo_user=paid` — full schedule
- `/?demo_sample=1&demo_missing_price=1` — setup error for the missing price id
- `/?view=method`, `/?view=disclaimer`, `/?view=terms`, `/?view=privacy`
