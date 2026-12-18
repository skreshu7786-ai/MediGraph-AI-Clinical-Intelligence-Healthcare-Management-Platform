"""Laboratory Report Text / OCR Extraction and Reference-Range Evaluation.

Never auto-commits extracted values into patient records: extracted values stay
in `pending_review` until an authorized clinician manually verifies or corrects them.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Any

LAB_REFERENCE_RANGES: dict[str, dict[str, Any]] = {
    "fasting_glucose": {
        "label": "Fasting Glucose",
        "unit": "mg/dL",
        "low": 70.0,
        "high": 99.0,
        "critical_low": 50.0,
        "critical_high": 250.0,
        "reference_text": "70–99 mg/dL",
    },
    "hba1c": {
        "label": "HbA1c",
        "unit": "%",
        "low": 4.0,
        "high": 5.6,
        "critical_low": None,
        "critical_high": 9.0,
        "reference_text": "4.0–5.6 %",
    },
    "total_cholesterol": {
        "label": "Total Cholesterol",
        "unit": "mg/dL",
        "low": 100.0,
        "high": 199.9,
        "critical_low": None,
        "critical_high": 300.0,
        "reference_text": "< 200 mg/dL",
    },
    "ldl_cholesterol": {
        "label": "LDL Cholesterol",
        "unit": "mg/dL",
        "low": 0.0,
        "high": 99.9,
        "critical_low": None,
        "critical_high": 190.0,
        "reference_text": "< 100 mg/dL",
    },
    "hdl_cholesterol": {
        "label": "HDL Cholesterol",
        "unit": "mg/dL",
        "low": 40.0,
        "high": 120.0,
        "critical_low": 25.0,
        "critical_high": None,
        "reference_text": ">= 40 mg/dL",
    },
    "triglycerides": {
        "label": "Triglycerides",
        "unit": "mg/dL",
        "low": 0.0,
        "high": 149.9,
        "critical_low": None,
        "critical_high": 500.0,
        "reference_text": "< 150 mg/dL",
    },
    "creatinine": {
        "label": "Serum Creatinine",
        "unit": "mg/dL",
        "low": 0.6,
        "high": 1.3,
        "critical_low": None,
        "critical_high": 3.0,
        "reference_text": "0.6–1.3 mg/dL",
    },
}

_BIOMARKER_PATTERNS: dict[str, re.Pattern[str]] = {
    "fasting_glucose": re.compile(
        r"(?:fasting\s+blood\s+glucose|fasting\s+glucose|glucose(?:\s+fasting)?|fbg)\s*[:=\-]?\s*(\d{2,3}(?:\.\d{1,2})?)",
        re.IGNORECASE,
    ),
    "hba1c": re.compile(
        r"(?:hba1c|a1c|glycated\s+hemoglobin)\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)\s*%?",
        re.IGNORECASE,
    ),
    "total_cholesterol": re.compile(
        r"(?:total\s+cholesterol|cholesterol\s+total)\s*[:=\-]?\s*(\d{2,3}(?:\.\d{1,2})?)",
        re.IGNORECASE,
    ),
    "ldl_cholesterol": re.compile(
        r"(?:ldl(?:\s+cholesterol|\-c)?)\s*[:=\-]?\s*(\d{2,3}(?:\.\d{1,2})?)",
        re.IGNORECASE,
    ),
    "hdl_cholesterol": re.compile(
        r"(?:hdl(?:\s+cholesterol|\-c)?)\s*[:=\-]?\s*(\d{2,3}(?:\.\d{1,2})?)",
        re.IGNORECASE,
    ),
    "triglycerides": re.compile(
        r"(?:triglycerides|tg)\s*[:=\-]?\s*(\d{2,4}(?:\.\d{1,2})?)",
        re.IGNORECASE,
    ),
    "creatinine": re.compile(
        r"(?:serum\s+creatinine|creatinine)\s*[:=\-]?\s*(\d{1,2}(?:\.\d{1,2})?)",
        re.IGNORECASE,
    ),
}


def evaluate_reference_flags(values: dict[str, float]) -> dict[str, dict[str, Any]]:
    """Evaluate extracted numeric lab values against clinical reference ranges."""
    flags: dict[str, dict[str, Any]] = {}
    for key, raw_val in values.items():
        if raw_val is None or key not in LAB_REFERENCE_RANGES:
            continue
        val = float(raw_val)
        spec = LAB_REFERENCE_RANGES[key]
        status = "normal"
        if spec["critical_high"] is not None and val >= spec["critical_high"]:
            status = "critical_high"
        elif spec["critical_low"] is not None and val <= spec["critical_low"]:
            status = "critical_low"
        elif val > spec["high"]:
            status = "high"
        elif val < spec["low"]:
            status = "low"
        flags[key] = {
            "label": spec["label"],
            "value": round(val, 2),
            "unit": spec["unit"],
            "reference_range": spec["reference_text"],
            "status": status,
            "is_abnormal": status != "normal",
        }
    return flags


def extract_text_from_file(file_path: Path, ext: str) -> tuple[str, str, bool]:
    """Extract readable text from TXT/CSV/JSON, digital PDFs, or images (when Tesseract exists).

    Returns `(text, extraction_engine, ocr_available)`.
    """
    ext_low = ext.lower()
    tesseract_bin = shutil.which("tesseract")

    if ext_low in {".txt", ".csv", ".json"}:
        return file_path.read_text(encoding="utf-8", errors="ignore"), "plain_text", True

    if ext_low == ".pdf":
        text = ""
        try:
            import fitz  # PyMuPDF

            with fitz.open(str(file_path)) as doc:
                text = "\n".join(page.get_text("text") for page in doc).strip()
            if text:
                return text, "pymupdf_text", True
        except Exception:
            pass

        try:
            from pypdf import PdfReader

            reader = PdfReader(str(file_path))
            text = "\n".join((page.extract_text() or "") for page in reader.pages).strip()
            if text:
                return text, "pypdf_text", True
        except Exception:
            pass

        if tesseract_bin:
            try:
                import fitz
                import pytesseract
                from PIL import Image
                import io

                ocr_chunks: list[str] = []
                with fitz.open(str(file_path)) as doc:
                    for page in doc:
                        pix = page.get_pixmap(dpi=180)
                        img = Image.open(io.BytesIO(pix.tobytes("png")))
                        ocr_chunks.append(pytesseract.image_to_string(img))
                ocr_text = "\n".join(ocr_chunks).strip()
                return ocr_text, "pytesseract_pdf_ocr", True
            except Exception:
                return "", "ocr_failed", True
        return "", "scanned_pdf_tesseract_missing", False

    if ext_low in {".png", ".jpg", ".jpeg"}:
        if tesseract_bin:
            try:
                import pytesseract
                from PIL import Image

                ocr_text = pytesseract.image_to_string(Image.open(str(file_path))).strip()
                return ocr_text, "pytesseract_image_ocr", True
            except Exception:
                return "", "ocr_failed", True
        return "", "tesseract_binary_missing", False

    return "", "unsupported_format", False


def parse_lab_biomarkers(raw_text: str) -> dict[str, float]:
    """Extract numeric clinical laboratory biomarkers from unstructured report text."""
    extracted: dict[str, float] = {}
    if not raw_text:
        return extracted
    for key, pattern in _BIOMARKER_PATTERNS.items():
        match = pattern.search(raw_text)
        if match:
            try:
                extracted[key] = round(float(match.group(1)), 2)
            except ValueError:
                continue
    return extracted
