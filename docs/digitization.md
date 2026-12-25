# Private examination reconstruction (M4.1)

This is an assisted drafting workflow. It can produce an incorrect draft. **Human verification by a subject teacher is always required** before a draft is used. A successful render, a passing `verify` or a matching score total does not prove correctness.

Keep originals, workspaces, generated PDFs, crops and review data outside the checkout and web roots. No PDFs, extracted text, crops, previews, review reports or other generated artifacts are committed to Git. The workflow has no upload, publication or download step. Use one operator per workspace and keep a private backup.

## Language mode

- **Default: English only.** Questions are extracted, verified and rendered in English. OCR uses `eng` and `osd`.
- `--question-languages en` selects this mode explicitly. `--question-languages en,ml` is the only other valid value. Anything else is rejected.
- The mode comes only from the command line. Environment variables and saved workspace settings never select it. A workspace created in one mode refuses commands that request the other mode (`document.json` records `question_languages`, schema 2; schema 1 documents are migrated).
- **Malayalam question processing is dormant.** The code for Malayalam OCR, extraction, pairing, validation and rendering is kept and tested, and runs only with `--question-languages en,ml`. To reactivate it:
  1. Install the Tesseract `mal` trained data. `doctor` checks it only in `en,ml` mode.
  2. Pass `--question-languages en,ml` to every action on that workspace.
  3. Run the `en,ml` tests in `digitize_tool/test_engine.py`.
- **The bilingual cover is mandatory in every mode.** Page 1 always carries the English and Malayalam general instructions from the master template, so the Malayalam font (Noto Serif Malayalam) is required even in `en` mode. The cover must fit one page; overflow is an error. The internal paper code is never printed.

## Platform setup

Use Python 3.13 (3.12 also works) in a separate environment; the web app does not need these packages. Node.js is needed for the existing M4 taxonomy. Tesseract 5 needs `eng` and `osd` trained data (`mal` only for `en,ml`). Fonts are not included; supply the static files listed below. Use a private working folder with enough space for high-resolution crops.

### Windows PowerShell

`scripts/setup-digitization.ps1` needs no administrator rights, does not change the execution policy or the persistent PATH, and downloads no fonts. It finds Python, creates a virtual environment outside the checkout (default `$HOME\ExamReview\venv`), installs the pinned requirements and Playwright Chromium, looks for Tesseract and its trained data, creates the private font directory, lists the missing font files and runs `doctor`. `-Check` is a dry run. `-Bilingual` also requires `mal` and runs `doctor` with `--question-languages en,ml`.

```powershell
powershell -NoProfile -File scripts\setup-digitization.ps1 -Check
powershell -NoProfile -File scripts\setup-digitization.ps1
```

The script sets environment variables for its own process only. In each new PowerShell session set them again before running the tool:

```powershell
$base = Join-Path $HOME 'ExamReview'
$py = "$base\venv\Scripts\python.exe"
$env:Path = "C:\Program Files\Tesseract-OCR;" + $env:Path       # Tesseract on PATH, this session only
$env:TESSDATA_PREFIX = "C:\Program Files\Tesseract-OCR\tessdata" # only if trained data is elsewhere
$env:DIGITIZE_FONTS = "$base\fonts"                              # flat folder with the font files
& $py -m digitize_tool doctor
```

Without `DIGITIZE_FONTS` and Tesseract on PATH, rendering, OCR and several tests fail. `doctor` reports exactly what is missing.

Convert one paper (inspect, extract, render and verify in one step, no sign-off):

```powershell
$src = "$HOME\Documents\Physics\paper.pdf"   # example path; use your own
$w = "$base\review-paper"
& $py -m digitize_tool convert --input "$src" --work "$w"
& $py -m digitize_tool convert --input "$src" --work "$w" --json   # machine-readable summary
```

Correct, re-render and batch:

```powershell
Copy-Item "$w\review.json" "$w\edits.json"
# Edit edits.json: add "corrected" and/or "confirm": true on items you verified.
& $py -m digitize_tool correct --work "$w" --corrections "$w\edits.json"
& $py -m digitize_tool render --work "$w"
& $py -m digitize_tool verify --work "$w"
& $py -m digitize_tool batch --input "$HOME\Documents\Physics" --work "$base\batch" --output "$base\drafts" --dry-run
```

Remove `--dry-run` for a real batch after a representative pilot.

### Linux

```sh
sudo apt-get update
sudo apt-get install fonts-liberation fonts-noto-core fonts-dejavu-extra tesseract-ocr tesseract-ocr-eng tesseract-ocr-osd
python3.13 -m venv ../exam-env
. ../exam-env/bin/activate
python -m pip install -r digitize_tool/requirements.txt
python -m playwright install --with-deps chromium
export DIGITIZE_FONTS="$PWD/../fonts"
python -m digitize_tool doctor
python -m digitize_tool sample --work ../example
python -m digitize_tool convert --input ../source/paper.pdf --work ../review
python -m digitize_tool batch --input ../source --work ../batch --output ../drafts
```

For `en,ml` also install `tesseract-ocr-mal` and add `--question-languages en,ml` to every command. To collect the font files from a Linux installation:

```sh
mkdir -p ../fonts
python -c 'import shutil,pathlib,json; [shutil.copy2(next(pathlib.Path("/usr/share/fonts/truetype").rglob(name)), "../fonts") for _,name,_,_ in json.load(open("digitize_tool/master.json",encoding="utf8"))["fonts"]]'
```

Other variables: `DIGITIZE_CHROMIUM` (explicit Chromium executable; `doctor` still launches it), `TESSDATA_PREFIX` (alternative trained data). Tesseract and font settings are process-local; nothing persistent is changed.

### Fonts

Font filenames are exact and are checked, including the internal PostScript name. Missing, wrong or unexpected fonts, and characters without a glyph, are errors.

| Family | File | Licence |
| --- | --- | --- |
| Liberation Serif (Latin text; substitute for Times New Roman) | `LiberationSerif-Regular.ttf`, `-Bold.ttf`, `-Italic.ttf`, `-BoldItalic.ttf` | SIL OFL 1.1 |
| Noto Serif Malayalam (cover and `en,ml` text; substitute for the source Malayalam face) | `NotoSerifMalayalam-Regular.ttf`, `NotoSerifMalayalam-Bold.ttf` | SIL OFL 1.1 |
| DejaVu Sans (supplemental symbols) | `DejaVuSans.ttf` | Bitstream Vera / DejaVu licence |
| DejaVu Math TeX Gyre (formulas) | `DejaVuMathTeXGyre.ttf` | GUST Font Licence |

These are substitutes for the source fonts, so letterforms and line wrapping differ from the original paper. Use the same font release on every machine; `doctor` reports SHA-256 values for comparison. Keep the licence notices with any separately distributed fonts, and do not substitute other system fonts.

## Commands

| Action | Purpose |
| --- | --- |
| `doctor` | Run real checks: Python, Node.js, packages, Tesseract and languages, fonts, Chromium launch with an offline bilingual render, write access. Prints Windows remediation text; exit 2 on any mandatory failure. |
| `inspect` | Check the source PDF with the M4 inspector. |
| `extract` | Extract text, structure, figures and tables into the workspace. |
| `convert` | Inspect, extract, render and verify in one run. Reuses an existing document for the same checksum so corrections survive a rerun. Writes reports even when rendering fails. Never signs off or hands off. `--json` prints the summary as JSON. |
| `correct` | Apply operator corrections (see below). |
| `render` | Produce the draft PDF and page previews. |
| `verify` / `report` | Recompute validation, write `review.json`, `mathematics.json`, `academic.json` and `review.html`. |
| `benchmark` | Compare automatic and assisted results with `--expect-questions` and `--expect-maximum`; checks the source checksum before and after; writes private `benchmark.json`. Optional `--input` names the source PDF. |
| `batch` | Convert a folder, one workspace per checksum, with `batch.json` and `events.jsonl`. |
| `signoff` | Record a named reviewer's local attestation (`--reviewer`). |
| `handoff` | Copy a signed-off, rights-cleared candidate to a private `--inbox`. |
| `sample` | Render a synthetic sample. |

Repeat `--output PATH.pdf` for render, verify, signoff and handoff when not using the default `draft.pdf`. `--state` points to M4 `state.json` for checksum-matched metadata; never export that file.

**Exit codes:** 0 success, 2 error, failed document or failed doctor check, 3 `verify` found the document not academically verified.

### review.html

`verify` writes a self-contained `review.html` in the workspace. It works offline, carries a restrictive Content-Security-Policy, lists review items by priority (P0 first), and embeds validated PNG crops and sanitized MathML. All fields from the document are escaped, so the file does not run content from the paper. Open it locally and keep it private; it contains source crops.

## Review workflow

1. **Run `convert`.** Read the summary, then open `review.html` and the page previews.
2. **Correct items.** Copy `review.json` to `edits.json`. Each item carries `index`, `path`, the current `value` and its `digest`. Add a `corrected` object, a `"confirm": true` flag, or both, and run `correct`. A correction is rejected when the node changed since the review copy was made, so stale edits cannot overwrite newer work.
3. **Confirm flow.** Review state is bound to content. A node is confirmed only when its `checked` field equals its `content_digest`, a SHA-256 over all academic content and source evidence of the node and its children plus referenced crops. `"confirm": true` sets `checked` after the patch is applied. Patches cannot set `checked` or `status`. Any edit to a node changes its digest, drops its confirmation and changes every ancestor's digest, so a confirmed parent never hides a pending part, option or alternative. Older flags (`status: "checked"`, `cover_checked: true`, `pairing_checked: true`) no longer clear anything.
4. **Render and verify again.** Repeat until no P0 or P1 item and no structural error remains. `signoff` and `handoff` are refused while any remain.
5. **Check against the original.** Compare every page, notice and diagram with the source. `signoff` binds a private local attestation to the document, template, assets and PDF checksums. It is not a digital signature. A new render may need a new sign-off.

### Mathematics

Math is held as a structured tree. Plain text and MathML are parsed to the same form and compared by canonical form, so a changed sign, exponent, subscript, fraction or operator is reported even when the text looks similar. Minus signs are equal across code points; `+` and `−` never are.

- MathML accepts only the whitelisted elements and no attributes. Malformed or disallowed MathML is a structural error. Example: `<math><msup><mi>x</mi><mn>2</mn></msup></math>`.
- **XML-legal characters.** Characters that are illegal in XML (for example control characters from OCR) are dropped only from the trees used for comparison. The raw fields are not changed. Each removal creates a **sanitization review item** that shows the field and the removed characters. Resolve it by correcting the text or MathML and confirming.
- Results go to `mathematics.json` in separate `machine` and `human` sections. A machine match is not a human confirmation.
- **Limits.** OCR does not reliably recognise formulas. Matching a canonical form shows that two representations agree, not that either agrees with the original paper. Inspect decimal points, signs, exponents, vectors, units and chart labels visually.

### Score validation

`verify` parses scores such as `(2)`, `[2]`, `1 + 1`, `½` and `1½`, and checks:

- printed section equations (`questions × points = total`) against the arithmetic;
- each question score against its section points, part sums, and OR alternatives;
- section order and contiguity, missing numbers, duplicate numbers and numbers outside sections;
- the computed maximum attainable score (including optional sections with `take` less than the count) against the printed maximum;
- unsupported score text, which is a P0 item.

### Handoff restrictions

Keep `rights.status` as `pending` until independent redistribution clearance. Preserve publisher, source URL, attribution and `rights.marks`. A graphical watermark may escape OCR, so inspect the original. `handoff` needs a valid academic sign-off, verified rights evidence and a private `--inbox`; synthetic documents cannot be handed off. Rights and academic sign-off are independent. Follow [M4](content/README.md) from scan through explicit owner approval. There is no automatic publication.

## Master template A-2

The layout follows Reference A, a private paper measured with PyMuPDF. Only numbers are stored, in `digitize_tool/master.json` under `measured`. No source text is kept.

| Element | Measured (points, Reference A) |
| --- | --- |
| Source page | 552.76 × 765.35; A-2 centres its content on A4 (offset 21.1, 38.3) |
| Content box | left 42.5, right 513.5, width 471.0; footer baseline 720.2 |
| Body text | 12 pt, line pitch 13.92 pt, option row pitch 20 pt |
| Question number / text | x 42.5 / 69.4; part text x 96.5; second option column text x 340.1 |
| Score | right edge at 513.5 |
| Page number | centred (x about 278); `P.T.O.` at the right on non-final odd pages |
| Cover title box | x 50.6 to 506.2, y 148.1 to 174.0, stroke 0.72 |
| Cover instruction box | x 42.5 to 508.8, y 263.0 to 682.8; item pitch 17.6 |

Output pages are A4. Black text on white is the default; branding is off by default. The source Malayalam face uses a legacy encoding, so Noto Serif Malayalam replaces it and its glyph size is not adopted. A-1 values from earlier drafts are superseded.

## Safety and privacy

- **Path safety.** Workspace, output, inbox and input paths are refused when they are, or pass through, a symlink, junction or other reparse point (Windows). The workspace must be outside the checkout. Work, source and output directories may not overlap, and an existing unrelated file is never overwritten.
- **Source files stay unchanged.** Checksums are verified before and after extraction and benchmark.
- **Untrusted input.** Browser rendering is offline. No PDF actions run. This is not a malware scanner; use an isolated account without network access for untrusted files. Keep `--mb 24`, `--pages 120` and the M4 object limits unless qualified. `--pixels` sets the OCR long side from 800 to 4000 (default 2400).
- **Privacy.** Do not commit PDFs, extracted text, crops, previews, reports, `benchmark.json` or sign-off files. Documentation and tests use only synthetic data and generic example paths.

## Batch and recovery

Batch creates one checksum directory per file, `batch.json` and `events.jsonl`. Duplicates are reported once. Rerun the same command to resume an interrupted batch; existing documents keep manual edits. Use a fresh workspace to change OCR options. New source bytes need a new workspace. Close open files on Windows before a rerun. Avoid simultaneous jobs in one workspace.

## Troubleshooting

- `doctor` fails on Tesseract: add its folder to PATH for the session and set `TESSDATA_PREFIX` if needed; list languages with `tesseract --list-langs`.
- Font errors name the missing file or wrong identity. Place the exact files in `DIGITIZE_FONTS`.
- Chromium fails to launch: run `python -m playwright install chromium`, or set `DIGITIZE_CHROMIUM`.
- Cover overflow or a clipped block: shorten or split at a safe part boundary and keep the continuation provenance.
- Workspace refuses a command: check that `--question-languages` matches the mode used to create it.
- Stale correction: regenerate `review.json` and copy the new `digest` and `value`.

## Limitations

Extraction is heuristic. Column recognition, OCR confidences, watermark marks, question continuity, table recovery, figure assignment and detection of missing formula parts can all be wrong, and scans often need extensive correction in mathematical passages. Native vector export, specialist equation recognition, exact language alignment, unrestricted layouts and unattended production use are not qualified. No external translation is used. Benchmark the first papers with a subject teacher before scaling.

Chromium (Playwright) was chosen over a TeX installation for Unicode shaping, MathML and predictable font embedding. The backend uses PyMuPDF under its AGPL option; review AGPL obligations before distributing the tool or running it as a network service. Playwright, Tesseract and OpenCV use Apache-family licences. This optional Python environment is separate from the static application.
