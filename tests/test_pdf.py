import os
import fitz
from app.services.pdf_service import extract_pdf_text


def test_extract_pdf_text(tmp_path):
    file_path = tmp_path / "resume.pdf"
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "Python developer with SQL experience")
    document.save(file_path)
    document.close()

    text = extract_pdf_text(str(file_path))
    assert "Python" in text
    assert "SQL" in text
