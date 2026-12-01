# Whodunit Night

Streamlit entrypoint: `apps/whodunit-night/app.py`.

An adults-only party kit. The host enters 4 to 12 guests (first names or nicknames, an adult age range, and an optional joke), a setting, and a tone. The app builds a plot first, checks that the clues leave exactly one culprit, and only then writes the kit.

**Naughty is the default.** The host has to acknowledge a content warning. Jokes in that mode are not topic-blocked. They are still fiction, and the kit never says a real guest did the thing. **Less naughty** is a PG-13 tone. There is no family mode, no under-18 age range, and no workplace edition.

This app is not deployed and it has no public URL. It does not create Stripe products or prices.

- **Free:** the cast (character name and one-line hook for each guest) and the opening scene.
- **Paid, one-time $19:** character booklets, three rounds of clue packets, the host guide, the solution, and a PDF. One page per character booklet. Edit any character, or regenerate the kit, for free.

If a kit is broken or unusable, regenerate it free. If the new kit is still unusable, email retirementaudit@gmail.com and the $19 is refunded. The price and that refund line are shown before checkout.

## Secrets

| Name | Required to boot | Used for |
| --- | --- | --- |
| `SUPABASE_URL` | yes | Login and `whodunit_kits` |
| `SUPABASE_KEY` | yes | Anon key, used with the signed-in host's session |
| `STRIPE_SECRET_KEY` | yes | Creating the Checkout Session and confirming the return. Use a test key. |
| `APP_URL` | yes | Checkout success and cancel URLs |
| `STRIPE_PRICE_ID_WHODUNIT` | no | The $19 one-time Price ID. Checkout stays closed until this is set. The app will not create the Price. |
| `WHODUNIT_UNLOCK_RECORD_TOKEN` | no | Matches the SHA-256 digest in `private.whodunit_unlock_gate`. Without it a paid return cannot be recorded. |
| `OPENAI_API_KEY` | no | Optional polish of the opening only. The kit is written without it. The call sets `store` to false and does not send age ranges or the account email. |

It does not read `STRIPE_PRICE_ID_ONETIME`, `STRIPE_PRICE_ID_LOANAUDIT`, `STRIPE_PRICE_ID_DEALERFEE`, or `UNLOCK_RECORD_TOKEN`. Do not commit secret values.

Create the $19 one-time Price in the Stripe Dashboard, in test mode, and paste the `price_...` id into the secret. Do not create it from this repo.

## Database

`supabase/migrations/20261201_whodunit_night.sql` is not applied. It adds `public.whodunit_kits` (row-level security, 30-day expiry), `private.whodunit_unlock_gate`, `public.record_whodunit_unlock`, and `public.delete_expired_whodunit_kits`. It reuses `public.unlocks` with product `whodunit_night`. After applying, store only the SHA-256 digest of `WHODUNIT_UNLOCK_RECORD_TOKEN` (the SQL file has the statement). Schedule `delete_expired_whodunit_kits` if you want the purge to run when nobody is logged in. The app also deletes that host's expired rows on sign-in.

The optional webhook sample understands `whodunit_night` so a payment cannot be written onto a Retirement Audit profile. Leave the function undeployed.

## Run locally

From this folder, so the theme in `.streamlit/config.toml` loads:

```bash
pip install -r requirements.txt
WHODUNIT_NIGHT_LOCAL_DEMO=1 streamlit run app.py
```

From the repo root:

```bash
WHODUNIT_NIGHT_LOCAL_DEMO=1 streamlit run apps/whodunit-night/app.py
```

Do not set `WHODUNIT_NIGHT_LOCAL_DEMO` on a hosted copy. It is ignored when the Stripe secret is a live key. The demo uses stand-in Supabase and does not call Stripe.

- `/?demo_sample=1` — free preview of the sample adult party
- `/?demo_sample=1&demo_tone=tamer` — the less-naughty sample
- `/?view=plan&demo_sample=1` — the input form filled in
- `/?demo_sample=1&demo_login=1&demo_terms=1` — the $19 checkout button, which does not contact Stripe
- `/?demo_sample=1&demo_user=paid` — the full kit and the PDF
- `/?checkout=success&session_id=cs_demo_paid&demo_sample=1&demo_login=1` — the return path, no Stripe call
- `/?view=terms` and `/?view=privacy`

```bash
python3 -m pytest tests
python3 export_samples.py
```

## Open items

- The USPTO search on the name "Whodunit Night" is still pending.
- The migration is not applied, the unlock-token digest is not stored, and the daily purge is not scheduled.
- The $19 Price does not exist yet. Paste a test-mode Price ID when you want Checkout to open.
- A lawyer should read the terms before any public launch. The pages name retirementaudit@gmail.com and do not leave bracket placeholders. The governing-law clause uses the Federal Arbitration Act and the same $50 liability cap as the other apps. Those other apps still have the state itself unpublished, so this page does not invent one.
- No public deploy.
