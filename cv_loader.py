"""
CV loader — reads your CV from a plain text file.

Place your CV text in: cv.txt (in the project root)

Tips for best matching results:
- Include your job title / headline at the top
- List your skills explicitly (e.g. "Skills: Python, SQL, React...")
- Include years of experience per role
- Mention preferred job types and locations
"""

from pathlib import Path

CV_PATH = Path(__file__).parent / "cv.txt"


def load_cv() -> str:
    """Load CV text from cv.txt. Raises FileNotFoundError if missing."""
    if not CV_PATH.exists():
        raise FileNotFoundError(
            f"CV file not found at {CV_PATH}. "
            "Create a cv.txt file in the project root and paste your CV into it."
        )
    text = CV_PATH.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError("cv.txt is empty. Please paste your CV content into it.")
    return text


def cv_preview(max_chars: int = 300) -> str:
    """Return a short preview of the loaded CV (for health checks)."""
    try:
        cv = load_cv()
        return cv[:max_chars] + ("..." if len(cv) > max_chars else "")
    except Exception as e:
        return f"[CV not loaded: {e}]"
