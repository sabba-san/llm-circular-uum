# LLM UUM verification map

This directory is the maintained source for verifying what LLM UUM users can do in the web UI. Read this index, then use the matching feature file as the recipe. Mechanics (launch, doctor, the `drive.mjs` commands, cleanup) are in `../SKILL.md`.

## Baseline preconditions

- `launch.sh` printed `ready:` for this run's port (default 18000, CDP 19000), and `doctor.sh` printed `DOCTOR OK`.
- `D=".claude/skills/verify/scripts/drive.mjs 19000"` and `EVIDENCE` are set from launch's last line.
- The browser profile is fresh (launch creates one), so the user is a guest with empty localStorage and the interface is in English. Recipes quote English labels; after a switch to BM (language.md) the same ids hold but the text changes.
- LLM mode is offline unless the journey says `--live-llm`.
- Never drive port 8000.

## Driving conventions

- Start each recipe with `node $D goto http://127.0.0.1:18000/` unless it says otherwise.
- Use the ids and classes the recipes name. Do not use coordinates or tab order.
- Act with `click`, `type` and `press`. Use `eval` only to read state.
- Every recipe that changes something checks it from a second view: a reload, a second page, or the users DB.

## Proof and skip reporting

- Save numbered screenshots to `$EVIDENCE`, taken before and after the key action, and Read them before you claim a visual result.
- Record the feature file and entry point with each proof.
- If an entry point cannot be reached, report the command you tried and the precondition that was missing. Do not count it as verified through a different entry point.

## Feature entry contract

Each file has an H1, one paragraph, then four H2s in order: `Sub-features`, `How to get to it (user POV)`, `Driving it with drive.mjs` (starts with `Preconditions:`), `Gotchas`.

## Features

- [Ask a question](./ask.md): the composer, the answer turn with citations, Sources, Recents.
- [Document catalog](./catalog.md): Documents & Forms list, filtering, opening a document in the viewer.
- [Form workspace](./form-workspace.md): opening a form, filling fields, saving a draft, reload persistence.
- [Account](./account.md): registering, being signed in, signing out, a wrong password, and the isolated users DB row.
- [Saved](./saved.md): bookmarking a document, the Saved view, and reload persistence.
- [Language](./language.md): the EN/BM switch on every page, and the choice carrying across pages.
