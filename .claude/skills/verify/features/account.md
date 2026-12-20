# Account

A visitor creates an account at `/register`, lands on `/` signed in, and sees their name in the sidebar account block. Accounts live in the run's own users DB (`USERS_DB_PATH=$STATE/users.db`), never in the shared Postgres.

## Sub-features

- `acct-register` covers the `/register` form: full name, email, role, optional staff/matric no. and PTJ, and password.
- `acct-session` sets an HttpOnly session cookie, and `/api/auth/me` returns `authenticated: true`.
- `acct-login` covers the `/login` form with `#loginEmail`, `#loginPassword` and `#loginRemember`.
- `acct-logout` is `#btnHeaderSignOut` in `#accountBlock`. It revokes all of the user's sessions (`user_sessions.revoked_at` set) and clears local storage.
- `acct-error` shows server errors in `#authFormError`, in the page language. Auth error JSON carries a `code` (`login_invalid`, `email_taken`, `password_short`, `rate_login`, ...) that `auth.js` maps to `std.srv.<code>` text.

## How to get to it (user POV)

- Click `Create account` or `Sign in` (`#linkSignIn`) in `#accountBlock` (bottom left). In BM they read `Cipta akaun` and `Log masuk`.
- Go straight to `/register` or `/login`.

## Driving it with drive.mjs

Preconditions:

- Baseline from README. The email has not been registered in this run's users DB.

- **Fill the form.** `node $D goto http://127.0.0.1:18000/register`, then `type` into `#regFullName` (`Verify Bot`), `#regEmail` (`verify-bot@example.test`) and `#regPassword` (`Verify-pass-1234!`). `#regRole` defaults to `student`. `node $D shot $EVIDENCE/30-register.png`.
- **Submit.** `node $D click '#btnAuthSubmit' && node $D waitjs 'location.pathname === "/" && document.querySelector("#accountBlock")?.innerText.includes("Verify Bot")' 15000`.
- **Check the session.** `node $D eval 'fetch("/api/auth/me").then(r=>r.json()).then(j=>j.authenticated)'` gives `true`. `node $D shot $EVIDENCE/31-signed-in.png`.
- **Check the stored row.** `./venv/bin/python -c "import sqlite3; print(sqlite3.connect('$STATE/users.db').execute('select email from users').fetchall())"` gives `[('verify-bot@example.test',)]`.
- **Sign out.** `node $D click '#btnHeaderSignOut' && node $D waitjs 'document.querySelector("#linkSignIn")' 15000`. `/api/auth/me` now gives `authenticated: false`, and `select revoked_at is not null from user_sessions` gives `[(1,)]`.
- **Wrong password.** `goto /login`, `type '#loginEmail' 'verify-bot@example.test'`, `type '#loginPassword' 'wrong-pass-1'`, `click '#btnAuthSubmit'`. `#authFormError` loses `.hidden` and reads `Invalid email or password.` (BM `E-mel atau kata laluan tidak sah.`), and the page stays on `/login`. `node $D shot $EVIDENCE/32-wrong-password.png`.

## Gotchas

- `/api/auth/me` has no `user.email` key by design, only `user.email_masked` (e.g. `v*****@example.test`). Check for the email in the users DB, not in that response.
- Registration is rate-limited to 5 per IP per 15 minutes, and login to 10 per IP and email. Repeated runs against one instance hit HTTP 429, so relaunch rather than looping.
- There is no `sqlite3` CLI on this machine. Use the venv Python one-liner.
- Without `USERS_DB_PATH`, accounts go to the Postgres in `DATABASE_URL`. `launch.sh` always sets it. Never start a server for verification any other way.
