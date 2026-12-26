# Private PDF preparation · M4.2

Run from the repository root. This package works independently of the site and digitization tool. Originals remain authoritative. Keep all inputs, profiles, evidence, reports and outputs private and outside the checkout. Use local absolute paths with no parent traversal, symbolic links, junctions or reparse points. Never put review data in a web root. Use a trusted, single-writer directory on a filesystem supporting hard links, such as NTFS or ext4.

## Windows 11 · PowerShell

Use Python 3.13 or 3.12. The helper creates an isolated environment, installs pinned dependencies and runs doctor. It makes no system PATH or policy changes. If scripts are restricted, use the manual steps below. Node is unnecessary for the sanitizer.

```powershell
git fetch origin
git switch feature/m4.2-document-sanitization
$src = 'D:\Projects\Devops\reference-files'
$root = 'D:\Projects\Devops\sanitization-review'
.\scripts\setup-sanitization.ps1 -Base $root
$py = "$root\sanitize-venv\Scripts\python.exe"
& $py -m sanitize_tool doctor
& $py -m unittest -v sanitize_tool.test_engine
$paper = "$src\Original-March-2025-Scanned.pdf"
& $py -m sanitize_tool inspect --input $paper
& $py -m sanitize_tool detect --input $paper --work "$root\detect"
$run = & $py -m sanitize_tool sanitize --input $paper --output "$root\trial.pdf" --work "$root\reports" --json | ConvertFrom-Json
$run
Start-Process $run.report
& $py -m sanitize_tool verify --input $paper --output "$root\trial.pdf" --work "$root\reports"
(Get-FileHash $paper).Hash -eq (Get-FileHash "$root\trial.pdf").Hash
```

Without approval this trial must retain identical bytes. Manual installation, using the same $root and $py above, is `py -3.13 -m venv "$root\sanitize-venv"` followed by `& $py -m pip install -r sanitize_tool/requirements.txt`. If a dependency is missing, check which interpreter is running and repeat installation. Tesseract 5 with eng.traineddata is optional. For OCR-assisted hints verify `tesseract --list-langs` in the same terminal. Set a session-local TESSDATA_PREFIX only when necessary.

## Batch acceptance

```powershell
& $py -m sanitize_tool batch --input $src --output "$root\derived" --work "$root\batch" --dry-run
& $py -m sanitize_tool batch --input $src --output "$root\derived" --work "$root\batch" --json
Get-ChildItem "$root\batch" -Filter review.html -Recurse
```

Use a fresh folder for changed settings. Inspect the summary even on failure. A single rejected PDF makes batch exit 2 while other files continue. The uploaded 2024 reference failed strict M4 inspection with PdfReadError. Keep it quarantined and seek a sound original. Do not use a repaired copy to bypass intake. The 2018 scan contains hidden text and mixed notices. The 2025 scan has independently invoked form artwork. Neither implies permission. The screenshots alone cannot establish PDF structure.

## Linux

```sh
python3.12 -m venv "$HOME/sanitize-venv"
. "$HOME/sanitize-venv/bin/activate"
python -m pip install -r sanitize_tool/requirements.txt
python -m sanitize_tool doctor
python -m ruff check sanitize_tool
python -m unittest -v sanitize_tool.test_engine
python -m sanitize_tool detect --input "$HOME/incoming/paper.pdf" --work "$HOME/review"
python -m sanitize_tool batch --input "$HOME/incoming" --output "$HOME/derived" --work "$HOME/review"
```

## Operator review and authorization

Each run returns a path to review.html. It includes source metadata, normalized boxes in manifest.json, page previews, region crops, differences, confidence heuristics and unresolved reasons. Read it offline. Compare originals and output at full resolution too. Check English and Malayalam, instructions, every sign and decimal, marks, graph scales, diagrams and all notices. Counts include multiple signals for one mark. Detection can miss overlays. Confidence describes heuristics only. Never authorize a question, figure, legitimate reference, publisher attribution, copyright or required notice. A matching domain can be academic text.

Optional private JSON passed via --profile can override these defaults.

```json
{"version":1,"terms":["HSSLIVE.IN","HSSLIVE"],"methods":["native","reconstruct","raster"],"threshold":0.85,"ocr":false,"workers":1,"regions":[]}
```

Terms match case-insensitively. Workers range from 1 to 4. Threshold ranges from 0.75 to 1. Review and overlap safeguards cannot be disabled. For a manually examined isolated white scan margin, add a region with sha256, one-based page and rect [left, top, right, bottom] as fractions of the unrotated crop area from the top left. Detect again with this profile. Regions only propose edits.

Provide a separate --authorization JSON array after documenting specific removal permission and reviewing each ID. Replace every placeholder. Use one record per original. Optional url and attribution carry private provenance. The tool records the assertion and cannot authenticate the grant. ID selection attests that the entire candidate is promotional only. Never bulk-approve candidates.

```json
[
  {
    "sha256": "<original SHA-256 in lowercase>",
    "ids": ["<specific 24-character ID from manifest.json>"],
    "reviewer": "<operator>",
    "evidence": "<private reference to actual authorization>",
    "promotional_only": true,
    "url": "",
    "attribution": ""
  }
]
```

```powershell
$profile = "$root\profile.json"
$auth = "$root\authorization.json"
& $py -m sanitize_tool detect --input $paper --profile $profile --work "$root\detect"
# After independent review and recording permission
& $py -m sanitize_tool sanitize --input $paper --output "$root\approved-edit.pdf" --work "$root\reports" --profile $profile --authorization $auth
& $py -m sanitize_tool verify --input $paper --output "$root\approved-edit.pdf" --work "$root\reports" --profile $profile --authorization $auth
```

Repeat identical paths, profile and authorization for verification. A mismatched document has no matching grant. Stale selected IDs fail. A blocked candidate stays in place. No automatic redistribution or publication follows. Use the independent [M4 rights workflow](content/README.md) for any derived candidate.

## Processing and assurance

1. M4 pypdf inspection rejects active or embedded content, encryption and structural failures. Default ceilings include 24 MiB, 120 pages, 30,000 objects and 32 million pixels per image. Additional caps bound operation counts, trial groups and report size. Use OS resource limits and isolated processing for untrusted files. This is neither malware removal nor secure redaction.
2. Native processing removes an eligible watermark annotation or detaches an independent balanced page stream. A composite stream can instead be rebuilt from parsed PDF operations excluding a reviewed q/Q group. Existing resources, graphics state, clipping and transforms remain in use. Trials compare the visible contribution and lost glyphs. Single image or Form invocations and transparent paths are candidates. Untagged interior image fragments and direct image masks are review-only to protect scanned academic ink. Layer names, coloured margins, faint sloping bands, rotated outlines and optional English OCR are also review signals. No global layer switch, cross-page resource deletion, translation, font replacement or academic OCR occurs. Hidden originals may remain in PDF resources.
3. Raster editing is limited to a single, unique, unrotated, full-page 8-bit DeviceRGB or DeviceGray image with no other text, drawings or annotations. A small operator-certified margin must be in the outer 15%, at most 4.5% of page area, with four white border pixels on every side. Only that box is whitened at native resolution. Blended, central or inseparable overlays stay. A white perimeter cannot identify academic ink inside a box. Reject any doubt during review.
4. Reopen staged bytes through M4 and compare page count, media and crop boxes, rotation, ordered Unicode glyphs, fonts, positions and rendering. Check every rendered pixel outside approved boxes at up to 2600 pixels on the long side, capped at 3× PDF coordinates. Scan edits additionally compare decoded original-resolution samples outside their boxes. Previews are smaller. Verify replays edits and checks hashes against the manifest. Differences outside allowed areas block output. Finite-resolution tests cannot prove semantic accuracy or visibility at every zoom. Always review overlaps and image-only scripts manually. Rewriting a signed PDF can invalidate signatures. Keep signed originals unchanged.
5. JSON is indented by default. --json compacts it. Exit 0 means completed checks, including manual review holds. Exit 2 means configuration, quarantine, processing, batch or verification failure. --dry-run on detect, sanitize or batch performs analysis without output. Batch mirrors relative folders with checksum filenames, skips exact duplicates and writes a unique batch summary. Progress goes to stderr. Rerun after interruption. Completed records are reused with matching source, settings, evidence and output checksums. Missing outputs can be regenerated from matching evidence. Changed or unrelated files are never replaced. Use fresh paths if a file is occupied, an authorization changes or an upgrade changes replay. Close locked PDFs on Windows.

## Dependency choices

The pinned M4 environment supplies pypdf (BSD-3-Clause) for strict inspection and operator parsing. PyMuPDF supplies MuPDF rendering, glyph tracing and page-local edits under its AGPL option. Review source availability and distribution obligations before redistribution or service use. No commercial licence was purchased. NumPy (BSD-3-Clause) handles local masks and samples. Optional Tesseract (Apache-2.0) supplies English detection hints only. A second structural editor such as pikepdf, plus OpenCV and Pillow, were unnecessary. Setup uses package downloads. Processing uses no network services.
