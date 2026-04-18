from __future__ import annotations

import fitz


def extract_text_from_pdf(file_path: str) -> str:
    with fitz.open(file_path) as document:
        return "\n".join(page.get_text("text") for page in document)
