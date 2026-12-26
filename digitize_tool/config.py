"""Feature configuration and language-mode helpers for the digitization engine.

Malayalam question processing is dormant in M4.1. The code for Malayalam OCR,
block extraction, bilingual pairing, validation and rendering is kept and
tested, but it runs only when the operator passes
``--question-languages en,ml`` on the command line. Environment variables and
saved workspace settings never select the mode.

To reactivate Malayalam question processing:

1. Install the Tesseract ``mal`` trained data (``doctor`` checks it in
   ``en,ml`` mode) and the Malayalam font listed in ``master.json``.
2. Pass ``--question-languages en,ml`` to every action. A workspace created in
   one mode refuses commands that request the other mode.
3. Run the ``en,ml`` regression tests in ``test_engine.py``.

``ENABLE_MALAYALAM_QUESTIONS`` documents the default and is not a runtime
switch. ``ENABLE_BILINGUAL_COVER`` keeps the English and Malayalam cover
instructions from the master template on page 1 in every mode.
"""

ENABLE_MALAYALAM_QUESTIONS = False
ENABLE_BILINGUAL_COVER = True

VALID_MODES = {"en": ("en",), "en,ml": ("en", "ml")}

_OCR = {"en": "eng", "ml": "mal"}


def parse_languages(value):
    """Return the language tuple for a CLI value; None selects ``en``."""
    if value is None:
        return VALID_MODES["en"]
    if not isinstance(value, str) or value not in VALID_MODES:
        raise ValueError(
            "Invalid question languages "
            + repr(value)
            + "; valid values: "
            + ", ".join(VALID_MODES)
        )
    return VALID_MODES[value]


def ocr_languages(langs):
    """Return the Tesseract language string, e.g. ``eng`` or ``eng+mal``."""
    langs = tuple(langs)
    if langs not in VALID_MODES.values():
        raise ValueError("Unsupported question languages " + repr(langs))
    return "+".join(_OCR[x] for x in langs)


def _recorded(doc):
    value = doc.get("question_languages")
    if value is not None:
        return list(value)
    # Schema 1 documents have no mode; bilingual blocks imply en,ml.
    if any(b.get("lang") == "ml" for b in doc.get("blocks", [])):
        return ["en", "ml"]
    return ["en"]


def migrate(doc):
    """Return a schema 2 copy of a schema 1 or 2 document; reject other schemas."""
    if doc.get("schema") not in (1, 2):
        raise ValueError("Unknown schema")
    doc = dict(doc)
    doc["question_languages"] = _recorded(doc)
    doc["schema"] = 2
    return doc


def resolve(question_languages=None, lang=None):
    """Resolve the CLI mode; the legacy ``--lang`` OCR string must agree."""
    langs = parse_languages(question_languages)
    if lang is not None:
        parts = tuple(sorted(str(lang).split("+")))
        if parts != tuple(sorted(ocr_languages(langs).split("+"))):
            raise ValueError(
                "--lang "
                + str(lang)
                + " does not match --question-languages "
                + ",".join(langs)
            )
    return langs


def guard(doc, langs):
    """Refuse a requested mode that differs from the workspace's recorded mode."""
    recorded = _recorded(doc)
    requested = list(langs)
    if recorded != requested:
        raise ValueError(
            "Workspace question languages are "
            + ",".join(recorded)
            + " but "
            + ",".join(requested)
            + " was requested"
        )
