# Ananthu Study workspace

## Reading and marking

Open an available resource from Question Papers. The address keeps the filtered catalogue in `from` and the reading page in `page`. Use the page field, arrows or page panel to move. The panel includes bookmarks and safe internal outline destinations. In Read mode, use normal scrolling and browser pinch zoom where supported. For document zoom use the magnifiers. Use Pan to move an enlarged page. The corner icon enters focus mode. The original page colours stay unchanged in dark mode.

Use the flag and drag across a question. Choose Important, Difficult, Completed, Revise again or Doubt, then add your own question label and note. The revision panel groups these by category and links back to the page. All notes & marks also lists ordinary annotations. Select opens the property editor, and Erase removes a whole mark. Choose Read to resume scrolling. Select text within one visible page before using Highlight text, Underline or Strike in More tools. A selection spanning several text boxes produces a group of separate marks with one undo step.

The ellipsis opens reading, file and backup settings. PDF export flattens visible marks, including labels and note pins, into a separate copy. It does not include the private note bodies, bookmark list, undo history or display settings. Share copies carefully because visible labels and ink are included. A JSON backup contains personal information in plain text. Keep it private.

| Reading | Marking | Recovery |
| --- | --- | --- |
| [Desktop](desktop.jpg) | [Annotation](annotation.jpg) | [Damaged PDF](error.jpg) |
| [Mobile](mobile.jpg) | [Revision panel](revision.jpg) | [Unknown ID](unavailable.jpg) |
| [Dark reader](dark.jpg) | [Focus mode](focus.jpg) | |

## Local test site

Use Node 24 and a Python environment. From the repository root, run the following commands in a clean test checkout.

```sh
npm ci
python -m pip install reportlab==4.4.10 Pillow==13.0.0
python scripts/fixtures.py
npx playwright-core install --with-deps chromium
STUDY_QA_BUILD=1 STATIC_EXPORT=1 NEXT_PUBLIC_STUDY_TEST=1 npm run build
python scripts/serve-test.py
```

Visit [the synthetic geometry lab](http://127.0.0.1:3000/study?id=test-text). Substitute test-scan, test-large, test-rotated, test-broken, test-missing or an unknown ID to exercise other states. To use hot reload instead, run `NEXT_PUBLIC_STUDY_TEST=1 npm run dev`. Never publish the test output. Fixture files are ignored by Git but are served by Next from public/papers while present. Use a clean checkout with the flag unset for production.

In another terminal run `npm test`, `node tests/browser.mjs` and `node tests/reader.mjs`. Set CHROMIUM to an installed executable if required. Set SCREENSHOTS to a temporary directory to retain visual evidence, backups and PDF copies. The Python HTTP helper binds to loopback only and emulates extensionless static URLs. CI runs checks on PRs and main pushes with read-only repository permissions.

## Architecture and M4 contract

- **Resolution.** Keep stable unique resource IDs in the typed catalogue. Use an available status and a same-origin documentRef such as `/papers/kerala/topic-2026.pdf`. Each path segment accepts letters, digits, underscores and hyphens. External URLs, traversal, redirects and arbitrary URL parameters cannot supply a document. Optional answerKeyId and solutionId reference other approved records. Name the official key and teacher solution clearly in metadata. Each related file has its own reading state. M4 must verify redistribution rights, safety, identity and file size before adding records.
- **Loading.** The study route imports PDF.js only after resolution. The direct API gives the app control of viewport geometry, text layers, task cancellation and page memory without a second React wrapper. The export library loads only on request. Page dimensions are collected in batches of 12. IntersectionObserver starts rendering near the viewport, cancels obsolete tasks and clears offscreen canvases. The main backing surface targets at most 2.8 million pixels, 4096 pixels per side and 2× DPR. Thumbnail surfaces target 40,000 pixels. The reader fetches the complete PDF and keeps source bytes for export and fingerprinting. It is not a range-streaming reader.
- **Geometry.** Coordinates are normalized to the unrotated visible PDF box, with the origin at the top left. Invert the combined intrinsic and reader quarter-turn for input, then draw in the canonical rectangle and rotate the overlay for display. CSS pixels and canvas backing pixels are independent. The exporter paints a transparent overlay only for marked pages and embeds it at the intersection of CropBox and MediaBox in PDF user space. Original page content stays vector or image as supplied. Marks become pixels, not editable PDF objects. The UI rotation preference does not rewrite the original rotation.
- **State.** IndexedDB database ananthu-study v1 contains sessions keyed by resource ID plus SHA-256 of the exact bytes. Any byte change starts an isolated session. Return to the original version to recover its notes. Session schema 1 includes marks, timestamps, bookmarks, relative scroll offset, page, zoom, fit, rotation, colour mode and reading mode. Autosave waits 250 ms and flushes on visibility change, navigation and teardown. Wait for Saved locally before closing. Browser eviction, a forced process stop or simultaneous tabs can lose changes. There is no cloud backup or cross-tab merge.
- **Import.** Restore replaces the current session after confirmation. Imports check schema, document key, page bounds, geometry, allowed tools, colours, properties, IDs and text limits. Import limits are 16 MB, 10,000 marks, 10,000 unique bookmarks, 250,000 total points, 50,000 points per stroke and one million combined label and note characters. Unknown fields are rejected. These additional import budgets do not invalidate existing local sessions. Future schema changes must add explicit migration before validation, with IndexedDB structure upgrades in onupgradeneeded. Unknown schemas fail closed. Storage failure leaves in-memory tools and JSON export available.
- **Security.** The reader uses canvas and selectable text without a scripting manager, interactive PDF forms, XFA, executable actions or a PDF hyperlink layer. External links in PDFs are inert. Only internal outline destinations are followed. Untrusted text is rendered as text. No annotations leave the browser. A downloaded source or exported copy is not a sanitized PDF. Validate documents before ingestion. Serve over HTTPS, restrict scripts and workers to trusted origins and never store secrets in public metadata.

## Dependencies and licensing

| Package | Use |
| --- | --- |
| pdfjs-dist 6.5.438, Apache-2.0 | Mozilla renderer, text extraction, outline and version-matched worker. The legacy build targets a broader browser range. |
| @cantoo/pdf-lib 2.11.1, MIT | Write annotated copies in the browser and preserve original page objects. |
| playwright-core 1.66.1 and axe-core 4.14.1 | Development-only Chromium and accessibility tests. |
| ReportLab and Pillow | Test-only Python tooling for original synthetic fixtures. |

Preserve the worker, CMap, font, WASM and library notices copied by scripts/worker.mjs. Do not serve a different worker version from a CDN. The npm audit at implementation reported no known vulnerabilities. Repeat the audit on dependency updates.

## Test evidence and limits

The standard test suite includes 15 baseline and 13 workspace checks. Browser automation covers catalogue navigation, page changes, rotation, zoom, drawing, revision, undo/redo, reload, JSON restore, downloads, outline, text selection, search, restricted storage, scans, errors and touch input. Chromium was run in Linux mobile emulation at 320, 360, 390, 430, 768, 1024 and 1440 CSS pixels plus an 800 × 360 landscape check. Axe reported zero violations in the initial desktop and mobile reader states. This does not establish WCAG conformance.

| Synthetic file | First opaque canvas sample | Canvas count after next page | Estimated RGBA bytes |
| --- | ---: | ---: | ---: |
| Four text pages, 5,984 bytes | 440 ms | 5 | 2,917,984 |
| 80 image-only pages, 3,771,307 bytes | 380 ms | 4 | 2,737,984 |

One warm localhost run in headless Chromium at 390 × 844. Times are navigation start to the first observed opaque pixel at (10,10), including polling overhead. Canvas bytes are width × height × 4 summed 800 ms after Next, excluding decoded images, JavaScript heap, worker, GPU and browser overhead. Caches and synthetic image compressibility affect results. These measurements do not predict cold-network performance or peak RAM.

Poppler rendered both sample copies independently. MuPDF compared page counts, dimensions, crop boxes, rotations and extracted text with the originals. On the rotated crop fixture the expected normalized rectangle from (0.2, 0.2) to (0.6, 0.6) produced changed-pixel bounds (0.1975, 0.1968) to (0.6023, 0.6017) at 2× including the stroke.

### Release limits

- Test on physical low-memory Android and iOS devices, Firefox and WebKit before broad release. Check stylus pressure, browser pinch behaviour, screen readers, restart persistence, quota exhaustion and realistic Malayalam documents. No physical device or non-Chromium browser was available here.
- Search matches case-insensitive substrings within extracted text runs. Highlighting covers the matching run. Phrases crossing runs can be missed. Scans have no OCR. Reading order and accessibility depend on source tagging and text quality.
- The viewer uses browser pinch zoom and immersive focus mode. There is no dedicated two-finger document-scale gesture, side-by-side comparison, freeform geometry editor or cloud sync.
- Very large PDFs, huge images, password-protected documents, complex fonts and signed or form-heavy files need separate qualification. Images over 32 million pixels are limited by the renderer configuration. Export may use substantial memory and can invalidate signatures. Keep the original and a JSON backup.


## Pre-merge safeguards

Writes are serialized per session key within this JavaScript context. A rejected transaction reports failure to the caller without poisoning the queue. A subsequent load waits for previously submitted saves. Catalogue and related-document links wait for a flush and offer a warning if saving failed. Browser pagehide is best effort. A forced shutdown cannot wait for asynchronous transactions. Avoid editing the same document in multiple tabs.

The selected colour persists across tools. Both highlighters default to yellow until a colour is chosen. The current URL never contains personal notes or document URLs.

For production, unset both study flags and remove generated test PDFs from public/papers. The build rejects leftover test files and the public test flag unless explicitly building the isolated static QA site. Run `STATIC_EXPORT=1 npm run build && node tests/production.mjs` from a clean checkout. Never publish an old out directory after a failed build.

### M4 storage boundary

Keep links keyed by stable resource ID. Prefer mapping a validated /papers/ path to an approved storage origin behind a same-origin host rewrite. For direct object hosting, change only the resolver and loader. Resolve opaque manifest keys using a fixed HTTPS origin and a configured bucket prefix. Reject credentials, unexpected ports, absolute input URLs, encoded path traversal, redirects and origins outside the exact allowlist. Restrict CORS and CSP connect-src to approved hosts, omit credentials, and never put storage secrets or signed private URLs in public manifests. Verify content type, byte limits and trusted digests at ingestion. Keep the byte fingerprint in the session key.

The reader still downloads full bytes before rendering, copies them for the worker and gathers all page proxies in batches. Export can allocate additional copies. Leaving aborts fetch, checks cancellation between buffering, hashing and import, and destroys the loading task on failure or teardown. In-progress hashing, module loading and already issued PDF operations may finish. Screen-based canvas limits do not bound total process memory. Qualify large scans on real devices before publication.
