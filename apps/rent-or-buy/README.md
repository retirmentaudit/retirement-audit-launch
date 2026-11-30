# Rent or Buy Check

Streamlit entrypoint: `apps/rent-or-buy/app.py`. The migration in this repo is not applied by this change.

Compare renting and buying from a price, a down payment, a mortgage rate, a rent, and a time horizon you type. Wealth at each year-end is what is left if the home is sold then, versus investing the cash that was not spent on the house at a return you type. Tax deductions are not estimated. Nothing here is a recommendation to rent or buy.

- **Free:** first-month housing cash for each path, who finishes ahead after the horizon you picked, and whether owning is ahead inside that horizon.
- **Paid, one-time $19:** the first month split into parts, a year-by-year wealth table, what-ifs for a shorter or longer stay and for different appreciation and rent growth, a CSV, and a PDF.

The mortgage payment is the standard fixed payment that amortizes the loan you described. Appreciation, rent growth, maintenance, and selling costs are your assumptions. Default percents are placeholders, not forecasts and not local tax rates.

## Secrets

| Name | Required to boot | Used for |
| --- | --- | --- |
| `SUPABASE_URL` | yes | Login, `housing_comparisons`, `unlocks` |
| `SUPABASE_KEY` | yes | Anon key, used with the signed-in user's session |
| `STRIPE_SECRET_KEY` | yes | Creating the Checkout Session and confirming the return. Test mode until Jacob says otherwise. |
| `APP_URL` | yes | Checkout success and cancel URLs |
| `STRIPE_PRICE_ID_RENTORBUY` | no | The $19 one-time Price ID. Checkout stays closed until set. |
| `RENTORBUY_UNLOCK_RECORD_TOKEN` | no | Matches the SHA-256 digest in `private.rent_or_buy_unlock_gate`. Without it a paid return can't be recorded. |

It does not read `STRIPE_PRICE_ID_ONETIME`, `STRIPE_PRICE_ID_LOANAUDIT`, `STRIPE_PRICE_ID_DEALERFEE`, `STRIPE_PRICE_ID_PAYOFF`, `UNLOCK_RECORD_TOKEN`, or `PAYOFF_UNLOCK_RECORD_TOKEN`. No ad pixels.

## What Jacob configures

Do not commit secret values. This app does not create Stripe products or prices.

1. In Stripe **test mode**, create a one-time Price for **$19** (not a recurring price) on a product such as "Rent or Buy Check — Full Comparison". Copy the Price ID (`price_...`).
2. Set `STRIPE_PRICE_ID_RENTORBUY` to that Price ID in this app's Streamlit secrets.
3. After review, run [`supabase/migrations/20261130_rent_or_buy.sql`](../../supabase/migrations/20261130_rent_or_buy.sql) in the Supabase SQL editor. It is not applied automatically. It adds `public.housing_comparisons`, `private.rent_or_buy_unlock_gate`, `public.record_rent_or_buy_unlock`, and `public.delete_my_rent_or_buy_unlock`. It reuses `public.unlocks` with product `rent_or_buy`.
4. Choose a long random string (at least 16 characters). Put it in `RENTORBUY_UNLOCK_RECORD_TOKEN`. Store only its SHA-256 digest:

```sql
insert into private.rent_or_buy_unlock_gate (id, token_sha256)
values (
  1,
  encode(extensions.digest(convert_to('PASTE_RENTORBUY_UNLOCK_RECORD_TOKEN', 'utf8'), 'sha256'), 'hex')
)
on conflict (id) do update set token_sha256 = excluded.token_sha256;
```

5. Set `APP_URL` to this app's public URL with no trailing path, once a host is chosen. Do not deploy until Jacob approves.

No service-role key is used. The anon key plus the signed-in user's session calls `record_rent_or_buy_unlock` only after the app has retrieved a paid Checkout Session for this Price ID.

## Tests and local demo

```bash
python3 -m pytest tests
RENT_OR_BUY_LOCAL_DEMO=1 streamlit run app.py
```

Don't set `RENT_OR_BUY_LOCAL_DEMO` on Streamlit Cloud. It is ignored when the Stripe secret is a live key.

- `/?demo_sample=1` — free preview for a $400,000 example and $2,200 rent
- `/?demo_sample=1&demo_login=1&demo_terms=1` — paywall with the checkout button (does not contact Stripe)
- `/?demo_sample=1&demo_user=paid` — year-by-year comparison
- `/?demo_sample=1&demo_missing_price=1` — setup error for the missing price id
- `/?view=method`, `/?view=disclaimer`, `/?view=terms`, `/?view=privacy`
