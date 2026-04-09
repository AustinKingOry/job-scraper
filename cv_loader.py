"""
CV loader — reads CV from cv.txt, or extracts text from a PDF.

The active CV is always stored as plain text in cv.txt.
Upload methods:
  - PDF   : extracted via PyMuPDF (fitz), then saved to cv.txt
  - Text  : pasted directly, saved to cv.txt
"""

from pathlib import Path

CV_PATH = Path(__file__).parent / "cv.txt"


def load_cv() -> str:
    """Load CV text from cv.txt. Raises if missing or empty."""
    if not CV_PATH.exists():
        raise FileNotFoundError(
            "No CV found. Upload a PDF or paste your CV text via the dashboard."
        )
    text = CV_PATH.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("cv.txt is empty. Upload a CV via the dashboard.")
    return text


def save_cv_text(text: str) -> int:
    """Save plain text CV. Returns character count."""
    text = text.strip()
    if not text:
        raise ValueError("CV text is empty.")
    CV_PATH.write_text(text, encoding="utf-8")
    return len(text)


def extract_pdf_text(pdf_bytes: bytes) -> str:
    """Extract all text from a PDF using PyMuPDF."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        raise ImportError(
            "PyMuPDF is not installed. Run: pip install pymupdf"
        )
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    pages = [page.get_text() for page in doc]
    doc.close()
    text = "\n\n".join(pages).strip()
    if not text:
        raise ValueError(
            "No text could be extracted from the PDF. "
            "The file may be a scanned image — try pasting the text instead."
        )
    return text


def save_cv_from_pdf(pdf_bytes: bytes) -> dict:
    """Extract text from PDF bytes and save to cv.txt."""
    text = extract_pdf_text(pdf_bytes)
    char_count = save_cv_text(text)
    return {"chars": char_count, "preview": text[:300] + ("..." if len(text) > 300 else "")}


def cv_preview(max_chars: int = 300) -> str:
    """Short preview of the loaded CV (used by /health)."""
    try:
        cv = load_cv()
        return cv[:max_chars] + ("..." if len(cv) > max_chars else "")
    except Exception as e:
        return f"[CV not loaded: {e}]"


def cv_status() -> dict:
    """Return CV status info for the dashboard."""
    try:
        text = load_cv()
        return {
            "loaded": True,
            "chars": len(text),
            "preview": text[:200] + ("..." if len(text) > 200 else ""),
        }
    except Exception as e:
        return {"loaded": False, "chars": 0, "preview": str(e)}
