import fitz


def extract_pdf_text(file_path: str) -> str:
    text_parts: list[str] = []
    with fitz.open(file_path) as document:
        if document.page_count == 0:
            raise ValueError("The PDF contains no pages.")
        for page in document:
            text_parts.append(page.get_text("text"))
    text = "\n".join(text_parts).strip()
    if not text:
        raise ValueError("The PDF appears to be empty or contains only images.")
    return text
