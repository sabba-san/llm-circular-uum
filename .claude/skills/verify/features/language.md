# Language

Every page has an EN/BM switch. The choice is stored in the `uum_lang` cookie (one year, path `/`) and mirrored to `localStorage.uum_lang`, so it carries across `/welcome`, `/login`, `/register` and the app. Switching re-renders the open view in place.

## Sub-features

- `lang-switch` is `.lang-switcher` with `button[data-lang-val="en"]` and `button[data-lang-val="ms"]` (`aria-pressed` marks the active one): in the sidebar rail on `/`, and in the header of `/welcome`, `/login` and `/register`.
- `lang-persist` sets `<html lang>`, the cookie and localStorage, so the next page opens in the same language.
- `lang-rerender` updates `[data-i18n]` text and `[data-i18n-attr]` attributes, and re-renders Catalog, Saved, the right pane and Form Studio (typed values kept).
- `lang-check` is `node scripts/check_bm_ui.mjs` (`./scripts/verify` step `bm-ui`): it fails on English UI text on six pages in BM. `--shots <dir>` saves EN and BM screenshots.

## How to get to it (user POV)

- Click `BM` or `EN` in the sidebar rail (bottom left) or in a standalone page header.

## Driving it with drive.mjs

Preconditions:

- Baseline from README. Fresh profile, so `document.documentElement.lang` is `en`.

- **Switch on welcome.** `node $D goto http://127.0.0.1:18000/welcome && node $D click '[data-lang-val="ms"]'`. `<html lang>` is `ms`, the BM button's `aria-pressed` is `true`, `localStorage.uum_lang` is `ms`, `document.cookie` has `uum_lang=ms`, and the Sign in nav link reads `Log masuk`.
- **Carries over.** `goto /login`: `#btnAuthSubmit span` reads `Log masuk`. `goto /?view=catalog`: `#catalogCountBar` reads `Menunjukkan 100 daripada <total> dokumen yang sepadan` and `#linkSignIn` reads `Log masuk`. `node $D shot $EVIDENCE/50-ms-catalog.png`.
- **Switch back live.** `node $D click '[data-lang-val="en"]'`. Without a reload, the count bar reads `Showing 100 of <total> matching documents`, `#linkSignIn` reads `Sign in`, and the cookie has `uum_lang=en`.

## Gotchas

- Document titles, codes, unit names and form-schema labels (Form Studio section titles and hints) are content and stay as written in either language.
- Server errors without a known `code` show the server's English text.
- The language is per browser, not per account.
