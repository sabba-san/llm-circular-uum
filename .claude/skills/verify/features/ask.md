# Ask a question

A user types a question about UUM procedures in the composer and gets an answer turn: the answer text, a "N cited · N checked" summary, numbered source cards in the right pane, and a Recents entry in the sidebar.

## Sub-features

- `ask-submit` submits a typed query with Enter or the send button.
- `ask-answer` renders the assistant turn with citations. Offline, it shows the "Limited mode · excerpts only" banner.
- `ask-sources` fills `#refsCardsList` with `.ref-card` items, and the header `Sources` count matches.
- `ask-recents` saves the thread to `#threadsList` and `localStorage.uum_threads`.

## How to get to it (user POV)

- Type in `#queryInput` ("Ask about a procedure or form") on `/` and press Enter.
- Type, then click `#btnSubmitQuery`.
- Click a starter question in `#heroStartersGrid` on the empty home screen.

## Driving it with drive.mjs

Preconditions:

- Baseline from README. Home is loaded and `#queryInput` is visible.

- **Type.** `node $D type '#queryInput' 'How do I apply for annual leave?' && node $D shot $EVIDENCE/01-typed.png`. The text is in the composer.
- **Submit.** `node $D press Enter`. A `.turn-user` bubble with the query appears, then a `.turn-assistant` with a spinner and a `.btn-cancel-turn` button.
- **Wait for the answer.** `node $D waitjs 'document.querySelector("#turnsContainer .turn-assistant .turn-assistant-actions") && !document.querySelector(".btn-cancel-turn")' 90000`. Offline answers take about 2–10 s; `--live-llm` can take up to 60 s.
- **Check the answer.** `node $D text '#turnsContainer .turn-assistant'` includes `cited ·` and numbered references. Offline, it contains `Limited mode · excerpts only` (after the `UUM Guide` label). `node $D shot $EVIDENCE/02-answer.png`.
- **Check the sources.** `node $D eval 'document.querySelectorAll("#refsCardsList .ref-card").length'` is greater than 0 (it was 6 for this query on 2026-12-19).
- **Check the side effect.** `node $D eval 'JSON.parse(localStorage.uum_threads).length'` is 1, and `#threadsList` shows the query title.

## Gotchas

- Offline answers are excerpts, not AI-written text. A pass offline proves retrieval, citations and rendering. It does not prove the quality of AI-written answers.
- `--live-llm` uses the Gemini free tier (about 20 requests a day). Do not loop with it.
- Wait for `.btn-cancel-turn` to disappear, not just for `.turn-assistant` to appear: that element exists from the moment you submit.
- A thread stays across reloads (`uum_last_session`). For a clean thread, click `#btnNewThread` first.
- `.turn-assistant-actions` is added only when the turn has answer prose (`.llm-prose`). An abstained or clarify answer may never get it; if the wait times out, check `!document.querySelector(".btn-cancel-turn")` and read the turn text.
- `uum_threads` is written for guests only. A signed-in user's threads sync to the server (`user_threads` in the users DB).
- Answer-turn form chips (`.form-chip-card`) carry a `Fill form` button (`.form-chip-fill`) that opens form-workspace.md.
