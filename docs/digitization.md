# Private examination reconstruction — M4.1

This is an assisted drafting workflow. It can produce an incorrect draft. Keep the originals, workspace, generated PDFs and all review data outside the checkout and web roots. No uploads, publication, downloads of papers or public manifests are part of this command. A scan may need substantial transcription, especially in mathematical passages. Use one operator per workspace and keep a private backup.

## Platform setup

Use Node 24 for the existing M4 taxonomy and Python 3.12 or 3.13. Install dependencies in a separate environment. The web app does not need these packages. Tesseract 5 must be on PATH with eng, mal and osd trained data. Use static TrueType faces from the same font release on every machine. Reported SHA-256 values allow cross-machine comparison. No font files are included. Use a private working folder with sufficient space for high-resolution crops.

### Windows PowerShell

From the checkout, with Python 3.13.3 and Node 24 installed, install Tesseract 5 and the three languages during setup. Supply the eight static font files listed in digitize_tool/master.json in the fonts folder. For example, collect the files from a matching Linux setup using the command below. Check permissions before transferring fonts. Substitute your actual source path. There is no need to activate the virtual environment or change execution policy.

```powershell
$base = Join-Path $HOME 'ExamReview'
New-Item -Type Directory -Force "$base\fonts" | Out-Null
py -3.13 -m venv "$base\venv"
$py = "$base\venv\Scripts\python.exe"
& $py -m pip install -r digitize_tool/requirements.txt
& $py -m playwright install chromium
$env:Path = "C:\Program Files\Tesseract-OCR;" + $env:Path
$env:TESSDATA_PREFIX = "C:\Program Files\Tesseract-OCR\tessdata"
$env:DIGITIZE_FONTS = "$base\fonts"
tesseract --list-langs
& $py -m digitize_tool doctor
& $py -m unittest digitize_tool.test_engine
& $py -m digitize_tool sample --work "$base\example"
$src = "$HOME\Documents\Physics\March-2025.pdf"
$w = "$base\review-2025"
& $py -m digitize_tool inspect --input "$src"
& $py -m digitize_tool extract --input "$src" --work "$w"
& $py -m digitize_tool render --work "$w"
& $py -m digitize_tool verify --work "$w"
& $py -m digitize_tool report --work "$w"
Copy-Item "$w\review.json" "$w\edits.json"
# Fill corrected objects in edits.json before continuing.
& $py -m digitize_tool correct --work "$w" --corrections "$w\edits.json"
& $py -m digitize_tool render --work "$w"
& $py -m digitize_tool batch --input "$HOME\Documents\Physics" --work "$base\batch" --output "$base\drafts" --dry-run
```

Remove --dry-run for a real batch after a representative pilot. Windows commands are provided for testing. Native Windows rendering and installation have not been qualified here.

### Linux

```sh
sudo apt-get update
sudo apt-get install fonts-liberation fonts-noto-core fonts-dejavu-extra tesseract-ocr tesseract-ocr-eng tesseract-ocr-mal tesseract-ocr-osd
python3.12 -m venv ../exam-env
. ../exam-env/bin/activate
python -m pip install -r digitize_tool/requirements.txt
python -m playwright install --with-deps chromium
python -m digitize_tool doctor
python -m unittest digitize_tool.test_engine
python -m digitize_tool sample --work ../example
python -m digitize_tool inspect --input ../source/paper.pdf
python -m digitize_tool extract --input ../source/paper.pdf --work ../review --lang eng+mal
python -m digitize_tool render --work ../review
python -m digitize_tool verify --work ../review
python -m digitize_tool report --work ../review
python -m digitize_tool batch --input ../source --work ../batch --output ../drafts
```

To collect the configured files locally, use the following from a working Linux installation.

```sh
mkdir -p ../fonts
python -c 'import shutil,pathlib,json; [shutil.copy2(next(pathlib.Path("/usr/share/fonts/truetype").rglob(name)), "../fonts") for _,name,_,_ in json.load(open("digitize_tool/master.json",encoding="utf8"))["fonts"]]'
```

Use DIGITIZE_CHROMIUM for an explicitly installed Chromium executable, DIGITIZE_FONTS for a flat font directory, and TESSDATA_PREFIX for alternative trained data. Doctor reports the selected renderer, actual font digests and installed languages. Use --lang eng or mal for monolingual OCR. Optional --state points to M4 state.json for checksum-matched metadata. Never export that state. Repeat --output PATH.pdf for render, verify, signoff and handoff if changing the default draft.pdf. The report command recomputes current status. Exit 0 denotes command success, 2 a failure or quarantine and 3 a verification review hold. Inspect the JSON even on success.

## Reference measurements

The design source was examined using pdffonts, PyMuPDF span origins, vector paths and rendered pages. The PDF has damaged stream lengths. Poppler reports errors and M4 strict inspection rejects it. Only the template measurements and instruction transcription are used. Do not relax ingestion checks.

| Element | Reference A, points from top left | A-1 adaptation |
| --- | --- | --- |
| Sheet | 552.756 × 765.354 (195 × 270 mm) | A4, centred original frame, approximately +21.26, +38.27 |
| Registration / name | x 198.48, baselines 70.55 and 95.51 | 156 pt indent within frame, 25 pt pitch |
| Heading | x 50.64–506.16, y 148.08–174.00, stroke 0.72, baseline 165.36 | 13.92 pt bold, −0.55 pt tracking, wrap by moving box top |
| Subject, timing and maximum | part baseline 209.51, subject 230.16, maximum 246.47 | 19 pt rows, 13.92 pt bold subject, 12 pt timing |
| Instructions | rounded rectangle (42.48, 263.04) to (508.80, 682.80), stroke 0.72 | 466.32 × minimum 419.76, radius 15, inset 16 |
| English bullets | x 77 and text x 94.8, first baseline 300, next about 17.8 later | 12 pt text, 13.6 pt line and 3.5 pt item gap |
| Body | x 42 for number, 69 for text, options at 69/312 with text 96/340 | 27 pt indent, 12 pt normal, 1.23 line height, 17 pt question gap, two-column options |
| Scores and pagination | right boundary around 510, page centre 274, footer baseline 720 | right float, page counter and odd-page P.T.O., no large code box |
| Mathematics | 12 pt symbols, superscripts about 9.1 pt raised 4 pt, rules about 0.75 | Chromium MathML metrics, Unicode or source fragments |

Times New Roman regular, bold, italic and bold italic are embedded subsets. Liberation Serif substitutes the Latin family. Its body is similar in width, with tighter heading tracking needed for the single-line title. SHREE-MALX-Boomika-0507 regular and bold use private glyph mappings. Noto Serif Malayalam replaces them for Unicode shaping. The source uses approximately 12.96 pt Malayalam. Noto has a larger visible body, so the locked settings use 11.1 pt body and 10.8 pt instructions. Letterforms and wrapping differ. Symbol, Cambria, DVB-TTSurekh Normal, Calibri Bold, Bold Italic and Italic, Arial and Helvetica also appear in the font inventory. DejaVu Math TeX Gyre and DejaVu Sans cover mathematical and supplemental symbols. Minor administrative text uses the same serif face as the main copy. No proprietary subsets are extracted for reuse. Use OFL releases of Liberation and Noto and keep applicable DejaVu, Bitstream and TeX Gyre notices with any separately distributed fonts.

The two assisted private drafts both measured 594.96 × 841.92 pt, heading baseline 204 pt and first English bullet baseline 339 pt. Both had the same configured font digests. The body margins measured approximately 64 pt on each side. Page previews were visually checked at contact-sheet scale with detailed spot checks. This does not establish pixel equality or absence of individual shaping errors. Original languages alternate by page in A. The renderer groups each language into its own run to accommodate variable lengths. Pagination, option positions and line breaks differ. A long cover can move the last language's instruction block to another page. Black text and white background are the default. Source assets can retain scan noise and colour.

## Processing and review

1. M4 inspects original bytes with pypdf before extraction. Keep --mb 24, --pages 120 and M4's object limits unless qualified. PyMuPDF supplies positioned native spans and rasterization. Large page images, short text and private encodings trigger Tesseract. OpenCV estimates skew, gutters, vertical dividers and bordered figures. Orientation uses OSD when available. OCR timeouts are 90 seconds per invocation. --pixels sets the long side from 800 to 4000 (default 2400). Use an isolated account with no network, limited CPU, RAM and disk for untrusted documents. This is not a malware scanner. Python decoding and the browser can still exhaust resources. Browser rendering is offline. MathML accepts only listed elements and no attributes. No PDF actions are invoked.
2. extraction.json retains machine evidence. Edit document.json, schema 1. source includes SHA-256, original name and page count. meta holds academic values and internal code. evidence lists per-field candidates, confidence and origins. Check every conflict and missing value, including duration, language and board. Title keys are class, exam_title, month, year and subject. exam_title is the optional qualifier before EXAMINATION. Use the instructions arrays from master.json only when confirmed by the paper. Each starts with the heading. Never apply a default calculator or timing rule to a different examination.
3. languages orders en and ml independently. Each block has kind, lang, text, page (one-based), bbox (left, top, right, bottom, normalized on the oriented page), crop, confidence and optional number, score, parts, options, table, math or asset. Raw page rotation and deskew are in pages. Native span origins are original PDF points. For manually cropped originals record the coordinate convention. Shared figures can reference a single assets/name.png from both languages. Review auto-detected figure candidates in pages and link the correct asset to a question. Place continuous text in parts in reading order. Add expected_parts and expected_options counts after checking the original. Use sections with first, last, take and points to model optional questions. Arbitrary weighted branching needs manual review.
4. Run render and inspect all preview images. Correct review.json through an edited copy. Each item identifies a block, source crop and original value. Set corrected to an object such as `{"text":"10⁻² m","asset":null,"unresolved":false,"printed_number":false,"status":"checked"}` only after verifying the source. Apply with `python -m digitize_tool correct --work ../review --corrections ../edits.json`. A changed source block rejects stale edits. For nested corrections replace parts or options in full. For document-level entries (index −1) edit document.json directly. Resolve conflicts and flags only after inspecting evidence. Set cover_checked and pairing_checked after comparison. Retain the original extraction and a separate change log. Render and verify again.
5. Review mathematics.json first. Compare decimal points, signs, exponents, vectors, chart labels and units visually in both languages. Token differences are prompts for inspection, including false positives. General OCR is insufficient for formula recognition. Use a crop or enter attribute-free MathML, for example `<math><msup><mi>x</mi><mn>2</mn></msup></math>`. Matrices use mtable. Replace any unresolved equation or passage crop with confirmed text or math and clear unresolved. For a non-equation diagram use kind figure with a source asset. Check the labels and table cells independently. P2 is reserved for low-risk Malayalam wording. Check meaning before sign-off. Neither successful rendering nor a score total proves correctness.
6. Verify every page against the supplied original, including source notices and missing diagrams. Set individual block status to checked after review. A named reviewer can attest via `python -m digitize_tool signoff --work ../review --reviewer "REVIEWER NAME"`. This binds a private local attestation to document, template, rendered asset and PDF checksums. It is not a digital signature. A new render may require another sign-off. Never use sign-off to bypass unresolved problems.
7. Keep rights.status pending. Preserve publisher, original source URL, rights.attribution, rights.marks and optional rights.mark_asset for protected marks. A graphical watermark may escape OCR. Inspect originals and supply the actual notice before any sharing. Set omit_marks only with documented authority in rights.permission. Optional branding is a top-level boolean, off by default. Attribution remains. A clean synthetic sample demonstrates a separate author-owned case. After independent redistribution clearance, set status verified, supply rights.evidence and attribution, regenerate and repeat academic sign-off. Only then can `python -m digitize_tool handoff --work ../review --inbox ../private-incoming` copy the hashed candidate. Synthetic handoff is disabled. Follow [M4](content/README.md) from scan through explicit owner approval. There is no automatic publication.

## Operations and limitations

Batch creates checksum directories, batch.json and events.jsonl. Review duplicates separately. Rerun to resume interrupted work. Existing documents retain manual edits. Use a fresh workspace to change OCR options or re-extract. New bytes require a new workspace. If a PDF output differs from the previous digest, choose a new name. Close open files on Windows. For clipped or oversized blocks split at a safe part boundary and keep continuation provenance. Missing fonts, unrecognized faces, unsupported glyphs or a rejected PDF require correction. Do not substitute random system fonts. Confirm the licencing of any added face. Keep PNGs below 15 MB and 16 million pixels. Back up private evidence. Avoid simultaneous jobs in one workspace.

Chromium via Playwright was selected over a TeX installation for native Unicode shaping, MathML, predictable browser embedding and measured layout before PDF output. It trades TeX's wider formula tooling for a smaller structured vocabulary. OCRmyPDF overlays do not reconstruct layout. The backend uses PyMuPDF under its AGPL option. Review AGPL obligations before distributing this tool or providing a network service. No commercial licence is purchased. This optional Python environment is separate from the static application. Playwright, Tesseract and OpenCV use Apache-family licensing. No reference PDF or reconstruction is in Git.

The real demonstrations needed operator-assisted transcription, manual region selection, source notice restoration, section and label correction and language pairing. The 2018 version had split questions, an unreliable embedded layer and shared diagrams. The 2025 version had alternating pages and particularly poor Malayalam. Extraction alone failed numbering and score checks. Neither is academically verified. Column recognition, OCR confidences, source marks, question continuity, table recovery and detection of missing formula components are heuristic. Native vector export, specialist equation recognition, automatic exact alignment, unrestricted layouts and unattended production conversion are unqualified. No external translation is used. Before scaling, double-check the first papers with a subject teacher and benchmark full review time and private disk requirements.
