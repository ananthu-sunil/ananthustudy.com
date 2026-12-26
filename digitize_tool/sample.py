from copy import deepcopy

from .render import MASTER


def sample(langs=("en", "ml")):
    doc = {
        "schema": 2,
        "question_languages": list(langs),
        "source": {"type": "synthetic"},
        "rights": {
            "permission": "Original sample",
            "omit_marks": True,
            "status": "private",
        },
        "meta": {
            "class": "plus-two",
            "month": "February",
            "year": 2026,
            "exam_title": "Model",
            "subject": "Mathematics",
            "maximum": 4,
            "duration": "30 Minutes",
            "cool": "15 Minutes",
            "part": "III",
        },
        "instructions": {k: deepcopy(MASTER[k]) for k in ["en", "ml"]},
        "languages": list(langs),
        "sections": [{"first": 1, "last": 2, "take": 2, "points": 2}],
        "blocks": [
            b
            for lang, lines in [
                (
                    "en",
                    [
                        "Answer both questions. Each carries 2 scores.",
                        "Simplify the following expression.",
                        "Find the derivative with respect to x.",
                    ],
                ),
                (
                    "ml",
                    [
                        "രണ്ട് ചോദ്യങ്ങൾക്കും ഉത്തരം എഴുതുക. ഓരോന്നിനും 2 സ്കോർ വീതം.",
                        "താഴെ കൊടുത്തിരിക്കുന്ന പദപ്രയോഗം ലഘൂകരിക്കുക.",
                        "x നെ ആസ്പദമാക്കിയുള്ള അവകലജം കാണുക.",
                    ],
                ),
            ]
            for b in [
                {
                    "kind": "section",
                    "lang": lang,
                    "text": lines[0],
                    "score": "2 × 2 = 4",
                },
                {
                    "kind": "question",
                    "lang": lang,
                    "number": 1,
                    "text": lines[1],
                    "math": "<math><mfrac><mrow><msup><mi>x</mi><mn>2</mn></msup><mo>−</mo><mn>9</mn></mrow><mrow><mi>x</mi><mo>−</mo><mn>3</mn></mrow></mfrac><mo>,</mo><mi>x</mi><mo>≠</mo><mn>3</mn></math>",
                },
                {
                    "kind": "question",
                    "lang": lang,
                    "number": 2,
                    "text": lines[2],
                    "math": "<math><mi>y</mi><mo>=</mo><msqrt><mrow><mn>1</mn><mo>+</mo><msup><mi>x</mi><mn>2</mn></msup></mrow></msqrt></math>",
                },
            ]
            if lang in langs
        ],
    }
    return doc
