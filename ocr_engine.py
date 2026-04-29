"""
ocr_engine.py — High-accuracy OCR module using EasyOCR (deep learning).

EasyOCR uses CRAFT text detection + CRNN recognition — the same class
of models that power Google Lens — giving dramatically better results
than traditional Tesseract, especially on:
  • CJK scripts (Chinese, Japanese, Korean)
  • Curved or rotated text
  • Low-contrast / noisy photos
  • Mixed-language documents

First run for each language will download the model (~10-50 MB).
Models are cached in  ~/.EasyOCR/model/  for subsequent runs.
"""

import easyocr
import numpy as np
from PIL import Image

# ── Cache of EasyOCR Reader instances (keyed by language tuple) ──
_reader_cache: dict[tuple, easyocr.Reader] = {}

# ── Script groups for auto-detection ────────────────────────
# EasyOCR can't mix all scripts in one Reader, so we try each
# group and pick the result with the highest average confidence.
_AUTO_DETECT_GROUPS = [
    ("Latin",   ["en"]),
    ("Chinese", ["ch_sim", "en"]),
    ("Arabic",  ["ar", "en"]),
    ("Japanese",["ja", "en"]),
    ("Korean",  ["ko", "en"]),
    ("Hindi",   ["hi", "en"]),
    ("Russian", ["ru", "en"]),
    ("Bengali", ["bn", "en"]),
    ("Thai",    ["th", "en"]),
    ("Tamil",   ["ta", "en"]),
]

# ── Language map: display name → EasyOCR language codes ─────────
OCR_LANGUAGES = {
    "Auto-Detect":           None,   # special: tries all script groups
    "English":               ["en"],
    "Chinese (Simplified)":  ["ch_sim", "en"],
    "Chinese (Traditional)": ["ch_tra", "en"],
    "Japanese":              ["ja", "en"],
    "Korean":                ["ko", "en"],
    "Hindi":                 ["hi", "en"],
    "Arabic":                ["ar", "en"],
    "French":                ["fr", "en"],
    "German":                ["de", "en"],
    "Spanish":               ["es", "en"],
    "Portuguese":            ["pt", "en"],
    "Russian":               ["ru", "en"],
    "Italian":               ["it", "en"],
    "Thai":                  ["th", "en"],
    "Vietnamese":            ["vi", "en"],
    "Turkish":               ["tr", "en"],
    "Polish":                ["pl", "en"],
    "Dutch":                 ["nl", "en"],
    "Ukrainian":             ["uk", "en"],
    "Bengali":               ["bn", "en"],
    "Tamil":                 ["ta", "en"],
    "Telugu":                ["te", "en"],
    "Marathi":               ["mr", "en"],
    "Gujarati":              ["gu", "en"],
    "Urdu":                  ["ur", "en"],
    "Indonesian":            ["id", "en"],
    "Malay":                 ["ms", "en"],
    "Nepali":                ["ne", "en"],
}


def get_available_ocr_languages() -> list[str]:
    """Return the list of OCR language display names for the UI."""
    return list(OCR_LANGUAGES.keys())


def _get_reader(lang_codes: list[str]) -> easyocr.Reader:
    """
    Return a cached EasyOCR Reader for the given language codes.
    Creating a Reader is expensive (~2-5 s) so we cache by lang tuple.
    """
    key = tuple(sorted(set(lang_codes)))
    if key not in _reader_cache:
        _reader_cache[key] = easyocr.Reader(list(key), gpu=True)
    return _reader_cache[key]


def _run_ocr(reader: easyocr.Reader, img_array: np.ndarray) -> list:
    """Run readtext and return raw results (bbox, text, confidence)."""
    return reader.readtext(img_array, detail=1, paragraph=False)


def _avg_confidence(results: list) -> float:
    """Calculate average confidence across all detected text regions."""
    if not results:
        return 0.0
    return sum(r[2] for r in results) / len(results)


def _results_to_text(results: list) -> str:
    """
    Convert raw EasyOCR results into readable text, sorted in natural
    reading order (top-to-bottom, left-to-right) and grouped into lines.
    """
    if not results:
        return ""

    # Sort top-to-bottom, left-to-right
    def _sort_key(item):
        bbox = item[0]
        top_y = min(p[1] for p in bbox)
        left_x = min(p[0] for p in bbox)
        return (top_y, left_x)

    results.sort(key=_sort_key)

    # Group into lines based on vertical proximity
    lines = []
    current_line_parts = []
    prev_y = None
    line_height_threshold = 0

    for bbox, text, conf in results:
        top_y = min(p[1] for p in bbox)
        bottom_y = max(p[1] for p in bbox)
        box_height = bottom_y - top_y

        if line_height_threshold == 0:
            line_height_threshold = box_height * 0.6

        if prev_y is not None and abs(top_y - prev_y) > line_height_threshold:
            if current_line_parts:
                lines.append(" ".join(current_line_parts))
            current_line_parts = [text]
        else:
            current_line_parts.append(text)

        prev_y = top_y
        line_height_threshold = box_height * 0.6

    if current_line_parts:
        lines.append(" ".join(current_line_parts))

    return "\n".join(lines).strip()


def _auto_detect_extract(img_array: np.ndarray) -> str:
    """
    Try multiple script groups and return the text from the group
    with the highest average OCR confidence.  This mimics how
    Google Lens auto-detects the script before running recognition.
    """
    best_text = ""
    best_confidence = 0.0
    best_group = ""

    for group_name, lang_codes in _AUTO_DETECT_GROUPS:
        try:
            reader = _get_reader(lang_codes)
            results = _run_ocr(reader, img_array)

            if not results:
                continue

            avg_conf = _avg_confidence(results)

            # Prefer results that actually found text with decent confidence
            if avg_conf > best_confidence:
                best_confidence = avg_conf
                best_text = _results_to_text(results)
                best_group = group_name
        except Exception:
            # Skip groups whose models aren't downloaded yet
            continue

    if best_group:
        print(f"[OCR Auto-Detect] Best match: {best_group} "
              f"(confidence: {best_confidence:.1%})")

    return best_text


def extract_text_from_image(image_path: str, ocr_lang: str = "Auto-Detect") -> str:
    """
    Open an image and extract text using EasyOCR's deep-learning pipeline.

    Parameters
    ----------
    image_path : str
        Path to the image file.
    ocr_lang : str
        Human-readable language name from OCR_LANGUAGES.
        "Auto-Detect" tries multiple script groups and picks the best.

    Returns
    -------
    str
        The extracted text, paragraphs joined by newlines.
    """
    # Load image once
    img = Image.open(image_path)
    img_array = np.array(img)

    # ── Auto-detect mode: try multiple scripts ──────────────
    if ocr_lang == "Auto-Detect" or OCR_LANGUAGES.get(ocr_lang) is None:
        return _auto_detect_extract(img_array)

    # ── Specific language mode ──────────────────────────────
    lang_codes = OCR_LANGUAGES[ocr_lang]
    reader = _get_reader(lang_codes)
    results = _run_ocr(reader, img_array)
    return _results_to_text(results)
