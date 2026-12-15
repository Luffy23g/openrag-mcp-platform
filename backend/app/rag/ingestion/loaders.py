import io
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

TEXT_SUFFIXES = {".txt", ".md"}


def extract_text(filename: str | None, data: bytes) -> str:
    """Return the plain text of an uploaded .txt, .md or .pdf file."""
    suffix = Path(filename or "").suffix.lower()
    if suffix in TEXT_SUFFIXES:
        text = data.decode("utf-8", errors="replace")
    elif suffix == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise ValueError("Password-protected PDFs are not supported yet")
            text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
        except PdfReadError as exc:
            raise ValueError("Could not read this PDF file") from exc
    else:
        raise ValueError("Unsupported file type. Upload a .txt, .md or .pdf file")
    return text.strip()