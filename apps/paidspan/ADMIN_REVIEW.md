# How a company response is reviewed

This note is for the person who operates the database. It is not linked from the public response page.

Paidspan does not publish a company's message. The lookup page never reads `paidspan_responses`. A request does not change the figures. Figures change only when a notary adds, edits, or deletes a pooled job, or turns pooling off.

This app has no admin screen and does not ship a service-role key. A person reviews requests in the Supabase SQL editor, which uses the database owner role. Do not put the service-role key in Streamlit secrets.

## Steps

1. A visitor submits the company response form. `public.submit_paidspan_response` stores the company name, contact email, and message with status `pending_review`. The form cannot set any other status.
2. The visitor sees a confirmation that the message was saved for review and is not shown on the lookup. The app does not list stored messages.
3. A reviewer opens the Supabase SQL editor and reads rows still marked `pending_review`.
4. The reviewer may reply by email to the contact address. That email is sent by the reviewer, not by the app.
5. The reviewer does not paste the message into the lookup, and there is no column for a public reply.
6. If an entry looks wrong, the notary who logged it corrects or deletes it under My jobs, or turns pooling off. That notary's jobs then leave the figures. The reviewer does not rewrite another person's job from the app.
7. If a row must be removed and the notary will not correct it, a dashboard admin can delete that row in the SQL editor. The write trigger allows the `postgres` and `supabase_admin` session users to do that. Re-enable nothing else; the app's own users still can change only their own rows.
8. The reviewer sets `status` to `reviewed` or `closed` in the SQL editor when the request has been handled. Setting `closed` fills `closed_at` if it is empty. Closing a request does not publish it. Set `dispute_open` to true when the request should be kept past the deletion date.
9. `public.delete_expired_paidspan_responses()` deletes rows with status `closed`, `dispute_open` false, and `closed_at` older than 24 months. The migration creates the `pg_cron` extension and schedules that function daily (`paidspan-daily-cleanup`, 07:15 UTC). Enable `pg_cron` in the Supabase dashboard before running the migration. If the extension cannot be created, the migration stops with an error. Turn on email confirmation in Supabase Auth so a session is not issued before the address is confirmed. The same job deletes an unconfirmed Paidspan signup reservation after one hour. Do not grant the cleanup function to `anon` or `authenticated`.

## What the reviewer does not do

- Publish the message, a rebuttal, or a rating.
- Tell the lookup to show a narrative about the company.
- Treat the request as verified proof that the figures are wrong. The figures stay user-reported and not verified either way.
