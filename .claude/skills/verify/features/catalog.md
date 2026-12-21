# Document catalog

The Documents & Forms view lists every indexed circular and form, with search and type filters. Clicking a row opens the document in the right-pane viewer. Forms that can be filled in also show a `Fill form` button that opens the form workspace.

## Sub-features

- `cat-list` shows `.catalog-item-card` rows and a count bar ("Showing 100 of 757 matching documents").
- `cat-search` filters rows as the user types in `#catSearchInput`.
- `cat-filter` narrows by type (`#catTypeSelect`) and college (`#catCollegeSelect`).
- `cat-open` opens a document in `#panelViewer`. PDFs show an inline preview (`#viewerBody iframe.pdf-iframe`) from `/api/document/<doc_id>/preview`. Other formats show a download card instead of an iframe.
- `cat-fill` uses `.btn-cat-fill` (label `Fill form`, BM `Isi borang`; only on student and PTJ forms) to open the form workspace (see form-workspace.md).
- `cat-bookmark` stars a row with `.btn-cat-bookmark` (see saved.md).

## How to get to it (user POV)

- Click `#navCatalog` ("Documents & Forms", with the total-docs badge) in the sidebar.
- Go straight to `http://127.0.0.1:18000/?view=catalog`.

## Driving it with drive.mjs

Preconditions:

- Baseline from README. `/health` reports `documents.total` greater than 0.

- **Open the catalog.** `node $D click '#navCatalog' && node $D wait '#catalogList > .catalog-item-card'`. `node $D text '#catalogCountBar'` reads `Showing N of <total> ...`.
- **Search.** `node $D type '#catSearchInput' 'leave'`, wait 1 s, and the count bar drops (it read `Showing 2 of 757 documents` on 2026-12-19).
- **Open a document.** `node $D click '.catalog-item-card' && node $D wait '#panelViewer'`. `node $D text '#viewerDocTitle'` names the document (`Maternity Leave Application Form`), and `node $D eval 'document.querySelector("#viewerBody iframe, #viewerBody embed, #viewerBody object")?.src'` ends in `/api/document/<doc_id>/preview#page=1`.
- **Proof.** `node $D shot $EVIDENCE/10-catalog-viewer.png`. The screenshot shows the filtered list and the preview.

## Gotchas

- The list pages at 100 rows. Rows past that need `#btnCatalogLoadMore`.
- `type` adds to what is already in the search box. Search only from a freshly loaded page, or the old query stays in the filter.
- Counts change after ingestion, so check that the count drops when you search rather than checking an exact number.
- The count bar says `matching` only while the list is cut to 100 rows (`Showing 2 of 757 documents` after a search). In BM it reads `Menunjukkan … daripada …`.
- If the first row is not a PDF there is no iframe; check for the download card instead.
