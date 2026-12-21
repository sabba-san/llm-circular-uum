# Saved

The Saved view collects what a user wants to keep: pinned chats, form drafts in progress, and bookmarked documents and forms. A guest's bookmarks live in localStorage; a signed-in user's sync to the server.

## Sub-features

- `saved-bookmark` stars a document with `.btn-cat-bookmark` on a catalog row (also the viewer toolbar star and source-card stars). The star gets `aria-pressed="true"` and `#badgeSavedCount` goes up.
- `saved-list` shows bookmarks in `#savedList` as `.catalog-item-card` rows, pinned chats in `#savedChatsList`, and drafts in `#savedDraftsList` (hidden when empty).
- `saved-remove` drops a bookmark with `.btn-remove-saved` (×). An empty list shows `.refs-empty-state`.
- `saved-persist` keeps guest bookmarks in `localStorage.uum_saved_items`; signed-in bookmarks go to `user_saved_items` in the users DB.

## How to get to it (user POV)

- Click `#navSaved` ("Saved") in the sidebar.
- Go straight to `http://127.0.0.1:18000/?view=saved`. A bare `/` reload always opens Ask.

## Driving it with drive.mjs

Preconditions:

- Baseline from README. Guest, `localStorage.uum_saved_items` is null.

- **Bookmark.** `node $D click '#navCatalog' && node $D wait '#catalogList > .catalog-item-card'`, then `node $D click '#catalogList > .catalog-item-card .btn-cat-bookmark'`. `#badgeSavedCount` reads `1` and the star's `aria-pressed` is `true`.
- **See it.** `node $D click '#navSaved' && node $D wait '#savedList > .catalog-item-card'`. `JSON.parse(localStorage.uum_saved_items).length` is 1. `node $D shot $EVIDENCE/40-saved.png`.
- **Reload.** `node $D goto 'http://127.0.0.1:18000/?view=saved' && node $D wait '#savedList > .catalog-item-card'`. `node $D text '#savedList .cat-item-title'` names the starred row (`1 - Intent To Submit Thesis` on 2026-12-20) and the badge still reads `1`.
- **Remove.** `node $D click '#savedList .btn-remove-saved'`. The badge reads `0` and `#savedList .refs-empty-state` exists.

## Gotchas

- Signing out clears local storage, so a guest run after a sign-out starts with no bookmarks.
- The badge counts saved documents plus pinned chats, not documents alone.
- `#viewSaved` rows reuse `.catalog-item-card`; scope selectors to `#savedList` or `#catalogList`.
