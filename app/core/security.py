from pathlib import Path
from fastapi import UploadFile

MAX_PDF_BYTES = 5 * 1024 * 1024


def validate_pdf_filename(filename: str) -> bool:
    return bool(filename and filename.lower().endswith(".pdf"))


def validate_upload_header(data: bytes) -> bool:
    return data.startswith(b"%PDF")

