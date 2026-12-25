# M4 content operations

The first batch is the owner's Kerala Higher Secondary Physics papers from 2017–2026. No owner documents or permissions have been supplied. Start with a small representative sample, then process the remaining papers. Leave answer keys and solutions blank. Keep files with uncertain ownership private. Do not collect proprietary keys.

[Excel template](inventory.xlsx) · [CSV headers](inventory.csv) · [Catalogue screenshot](catalogue.jpg) · [Reader screenshot](workspace.jpg)

## Set up a private workspace

Install Node 24 and Python 3.12. Run all commands from the repository root. On Linux use the following setup.

```sh
python3.12 -m venv ../study-env
. ../study-env/bin/activate
mkdir -p ../incoming/physics ../review
python -m pip install -r content_tool/requirements.txt
npm ci
```

On Windows use PowerShell.

```powershell
py -3.12 -m venv ../study-env
../study-env/Scripts/Activate.ps1
New-Item -ItemType Directory -Force ../incoming/physics, ../review
python -m pip install -r content_tool/requirements.txt
npm.cmd ci
```

If activation is restricted, substitute the environment's python.exe for python. Use private, access-controlled directories outside the checkout and any web root. Keep a backup of the originals and the entire review directory. Use one operator at a time with no concurrent builds or edits. Only process trusted operator spreadsheets. Run the importer with limited privileges and OS memory and CPU limits for unfamiliar documents.

## Receive, review and release

1. Place copies in ../incoming/physics. Subfolders such as 2025/march are fine. Keep this root and relative paths stable. No folders imply academic metadata. Keep the evidence archive separate.
2. Preview discovery, then create a private inventory and fully inspect all files.

```sh
python -m content_tool scan --input ../incoming --work ../review --dry-run
python -m content_tool scan --input ../incoming --work ../review
python -m content_tool validate --input ../incoming --work ../review
```

3. Copy ../review/inventory.xlsx to ../review/checked.xlsx. Edit the blue columns, close Excel, and import the copy. A UTF-8 CSV copy works too. Every successful non-dry run regenerates both inventories. Keep reviewed copies separately. Never use the blank template to create IDs.

```sh
python -m content_tool normalize --input ../incoming --work ../review --inventory ../review/checked.xlsx
```

4. Compare each original with the inventory. Check every page for completeness, legibility, correct language, publisher credits, private student data, extraneous attachments and embedded links. Verify rights independently. Select explicit IDs from the latest inventory. Replace RESOURCE_ID below with a real ID. Additional IDs can follow it, before options. Run the preview and inspect ../review/preview.json against your intended release, including all removals.

```sh
python -m content_tool approve RESOURCE_ID --input ../incoming --work ../review
python -m content_tool manifest --input ../incoming --work ../review
python -m content_tool publish --input ../incoming --work ../review --output . --dry-run
python -m content_tool publish --input ../incoming --work ../review --output .
node scripts/check-release.mjs
npm run build
```

5. Publish prepares local build inputs only. Use a clean checkout and a fresh out directory. On Linux run `STATIC_EXPORT=1 npm run build && node tests/production.mjs`. On Windows set `$env:STATIC_EXPORT="1"`, run `npm.cmd run build`, then `node tests/production.mjs` after success. Inspect the exported catalogue, viewer, downloads and source links. Never distribute the working directory. Do not commit PDFs or a populated manifest without the corresponding managed files. Regenerate the pair privately before each real build.

Every command accepts --dry-run and optional --mb 24 --pages 120 --objects 30000. Keep limits consistent. Success returns 0 even when individual files need review. Check counts, duplicates and quarantine in the JSON response. Invalid arguments or handled processing errors return 2. Stop on any nonzero status. The private state.json stores source paths, observations, review data and approval hashes. report.json describes the latest operation and events.jsonl records timestamped counts. Archive reports for an audit trail.

## Inventory rules

- A structured filename has nine double-underscore-separated fields. For example, `kerala__plus-one__science__physics__annual__2025__march__english__paper.pdf` describes the naming convention only. Existing filenames can remain unchanged. Review incomplete or uncertain data in the inventory. PDF title is informational. The normalized filename is a suggestion and never renames input.
- Edit board, class, streams, subject, exam, year, session, medium and type using [the site's taxonomy](../../src/catalogue/taxonomy.ts). Node loads the same configuration for Python. Use kerala, sslc/plus-one/plus-two, and comma-separated science, commerce or humanities as applicable. Use a blank stream for unrestricted common subjects or SSLC (none in filenames). English and Malayalam medium use english and malayalam. Use the printed session or sitting as a distinct stable label. English taxonomy keys normalize to lowercase hyphenated strings. Use the original display language for titles.
- Types are paper, model, notes, revision, answer-key and solution. Use answer-key only for a verified official key. Independently prepared teacher work belongs under solution. Exam, year and session currently apply to all types. Keep undated or exam-independent content pending rather than inventing a sitting. For an optional related key or solution set paper_id on the child. The parent must be a published candidate paper or model with identical academic fields except type. Only one of each is allowed. Reverse links are generated. Unavailable files never enable reader actions.
- Supply title, publisher and attribution as plain public text without paths. source_url is optional for hosted documents. Use a reviewed public HTTPS location without login, port, query, fragment, tracking, tokens or private information. Check the destination manually. The importer never contacts it. The public projection includes these values. Inspect them and the PDF itself for private data.
- Leave rights pending until the owner checks a licence or written authorization covering hosting and downloads. Record scope, rights holder, evidence reference and date privately in evidence. Preserve credits. Set rights to verified only with redistribution clearance. Public access alone is insufficient. For a reviewed publisher link use link-only with source_url and evidence of the review. This requires a locally inspected candidate, publishes no file and opens the publisher outside the reader. Use denied or decision reject to exclude. Set verification to verified after checking metadata and provenance. Clear decision review before approval. Record conflicts in notes. The CLI enforces evidence presence and explicit approval, it cannot establish legal validity.
- All other columns are generated. Keep IDs, paths, checksum, bytes, page count, PDF title, quality, reason, duplicate state, approval status, dates and answer_key unchanged. A subset of rows is acceptable with the original headers. Stale system fields and repeated IDs fail import. Avoid formulas and auto-converted dates. Regenerate a fresh copy after any rescan.

The [SCERT Kerala XI/XII document](https://scert.kerala.gov.in/wp-content/uploads/2022/11/Class-XI_Class-XII-revised.pdf) provides historical Physics context. Existing stream groups are browsing categories. Specific combinations, session eligibility and current school offerings still require source-year verification. No new official combinations are asserted. Add another board only with reviewed class, subject, exam and year configuration and tests.

## Validation, identity and conflicts

The scan recursively finds PDF extensions and caches size, nanosecond modification time and limits. Validate, manifest and publish re-inspect all candidates. A stable ID uses the first 24 hex characters of SHA-256 over the case-sensitive relative path. A rename creates a new ID. Restore the old path for continuity. Changed bytes at the same path retain identity, clear prior approval and require review again. M3 isolates sessions by document fingerprint. Preserve the old inventory before replacement.

Inspection hashes original bytes, checks signature and EOF, reads strictly with pypdf, rejects encryption, checks object counts, page content and crop dimensions, and flags active actions, scripts, embedded files and oversized images. Default limits are 24 MiB, 120 pages, 30,000 objects, 20–5,000 points per side, 32 million pixels per image and 4/32 MB decoded page/document content. M3 still buffers a complete file. Content decoding can allocate before limits take effect. Searchable, image-only, graphics and mixed classifications are heuristics. Blank separator pages and benign open actions can trigger review. This is neither malware scanning nor sanitization. No OCR, watermark removal or PDF rewriting occurs.

Discovery leads to metadata review, rights review, approved and locally published states. Invalid or missing files are logically quarantined in place. Ambiguous rows remain outside the release. Exact matches group by SHA-256. Potential conflicts compare board, class, subject, exam, year, session, medium and type across streams. Inspect both reports and original pages. Keep one exact copy approved and reject redundant sources while preserving provenance. Distinct editions require documented decisions and clear display titles. The tool never discards conflicting originals. An approval hash covers editable fields, identity and inspection details. It detects changes in trusted local state and is not a cryptographic signature from a reviewer.

## Storage and recovery

The public allowlist projects approved records in ID order, adds a slug and ISO timestamps and derives reverse references. Local.put rechecks the bytes and writes only digest keys. The generated public/papers/approved/manifest.json is the sole catalogue input. Hosted rows carry fileSize, pageCount, sha256 and documentRef. External rows have no document path. Private evidence, notes, filenames and workspace paths stay out. The build checks the directory, relationships, metadata, file lengths and digests. Keep the checkout trusted. A malicious operator able to rewrite both code and state is outside this model.

Each publish replaces the entire managed release. Missing, pending and rejected records disappear on the next successful publish. A changed review alone does not revoke an earlier export. For revocation, stop serving the affected release, rebuild, replace and purge caches. Staging and same-filesystem directory renames limit partial writes. There is a short gap between renames. Do not serve the staging checkout. If interrupted, preserve both copies, inspect .content-rollback and restore it to public/papers/approved when that directory is missing. Validate before retrying. For a locked workbook, close it and rerun scan. For stale IDs, restore the matching root and private state backup. Reconcile preview and release after any failure.

For future object storage implement Storage.put with the same digest check and prefix, upload before switching the manifest and retain the previous version for rollback. Prefer a same-origin rewrite of /papers/approved/ to a read-only approved bucket. Disable listing. Keep private records elsewhere. For direct access, map only validated digest keys to an exact HTTPS origin in trusted configuration, block redirects, restrict CORS to the site origin and GET/HEAD, and restrict CSP connect-src accordingly. Never accept a user URL or expose credentials. Use application/pdf and nosniff, revalidate manifests and HTML, and cache digest files immutably only where revocation terms permit. No storage service is provisioned.

## Measurements and tests

Run `python -m content_tool.benchmark` from the checkout. These Linux sandbox measurements used Python 3.12.16 and Node 24.24.0. Each size uses synthetic reviewed Physics rows in temporary storage. Generation includes validation, approval hash checking, projection, JSON encoding and a temporary file write. Parse measures JSON.parse once. The last three columns are median milliseconds across nine calls to the actual TypeScript discover function with all rows, a physics 2025 query and a Plus One 2025 filter.

| Rows | Raw bytes | Generate ms | Parse ms | All ms | Search ms | Filter ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 64,572 | 9.42 | 0.31 | 0.36 | 0.87 | 0.06 |
| 1,000 | 648,672 | 242.49 | 2.81 | 2.54 | 5.71 | 0.45 |
| 5,000 | 3,256,672 | 303.64 | 44.73 | 6.10 | 21.35 | 1.39 |
| 10,000 | 6,516,672 | 1,306.15 | 62.93 | 12.33 | 57.76 | 2.41 |

Shared host scheduling affects these results. They exclude PDF I/O, spreadsheet work, network, UI rendering and phone performance. Time full revalidation separately on the owner's documents. The catalogue already displays batches of 24. Start measuring mobile performance at 300–500. Plan grade/board partitions and an ID lookup index around 1,000, before shipping a multi-megabyte manifest. Pre-tokenize or move search off the main thread if measured queries approach 50 ms. A single client payload at 10,000 is unsuitable for the target phones.

Install the separate QA requirements only in a disposable test checkout with an empty catalogue. Run the steps in [Website checks](../../.github/workflows/ci.yml) in order. Run the production export first. Generate the viewer fixtures, then run `STUDY_QA_BUILD=1 python -m content_tool.pilot`. The pilot creates an original one-page Physics exercise, imports its inventory and exercises approval and publication. Build with all three QA flags shown in CI. Serve on loopback with scripts/serve-test.py. Run tests/content.mjs, tests/browser.mjs and tests/reader.mjs using Node. Never reuse this public directory or export for release. The QA marker and build guards are additional safeguards. Discard the QA checkout afterwards.

Python review uses pypdf for strict inspection, openpyxl with et-xmlfile and defusedxml for Excel, and Ruff for linting. No browser dependency was added. The pinned importer audit and npm audit returned no known vulnerabilities at review time. The isolated QA dependency audit flagged Pillow 13.0.0 (CVE-2026-137940) without a listed fix. Use it only with generated fixtures and recheck before the next run. Never install the QA stack to inspect owner content. Recheck with npm audit and pip-audit against both pinned lists.

## M5 release checklist

- [ ] Verify evidence per file, printed session, medium, correct stream, attribution and document privacy. Resolve duplicates and document all rejections.
- [ ] Qualify real English, Malayalam and scanned samples on affordable Android devices. Check page fidelity, search, zoom, annotation restoration, downloads, slow networks and storage. Synthetic checks included an 80-page image-only PDF. Physical phones, Windows and actual owner documents remain untested.
- [ ] Check rights withdrawal and rollback, patch QA dependencies where available, rehearse a clean private build and inspect all exported files. Keep the public source repository empty of bulk content and private workbooks.
- [ ] Validate static host route fallback, query preservation, MIME types, security headers, cache invalidation, transfer and storage limits. Obtain owner sign-off before deployment.
