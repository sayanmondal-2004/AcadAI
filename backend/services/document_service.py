import io
import zipfile
from pathlib import Path
from pypdf import PdfReader
from docx import Document

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TEXT_CHARS = 24000

def extract_document(filename: str, content: bytes) -> str:
    if not content or len(content) > MAX_FILE_BYTES:
        raise ValueError("Upload a nonempty document of at most 10 MB.")
    ext = Path(filename).suffix.lower()
    if ext not in {".pdf", ".docx", ".txt"}:
        raise ValueError("Only PDF, DOCX and TXT files are supported.")
    try:
        if ext == ".txt":
            text = content.decode("utf-8-sig")
        elif ext == ".pdf":
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted or len(reader.pages) > 100:
                raise ValueError("Use an unencrypted PDF of at most 100 pages.")
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                if sum(i.file_size for i in archive.infolist()) > 40 * 1024 * 1024:
                    raise ValueError("Expanded DOCX is too large.")
            doc = Document(io.BytesIO(content))
            text = "\n".join([p.text for p in doc.paragraphs] + [cell.text for table in doc.tables for row in table.rows for cell in row.cells])
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Unable to read document. Check its format and integrity.") from exc
    text = text.strip()
    if len(text) < 100:
        raise ValueError("Not enough readable text. Scanned PDFs require OCR, which is not supported.")
    if len(text) > MAX_TEXT_CHARS:
        raise ValueError("Document exceeds 24,000 extracted characters. Upload a shorter section.")
    return text
