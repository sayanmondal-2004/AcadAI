import io
import zipfile
from pathlib import Path
from pypdf import PdfReader
from docx import Document

MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_TEXT_CHARS = 500000

def _extract_document(filename: str, content: bytes) -> str:
    if not content or len(content) > MAX_FILE_BYTES:
        raise ValueError("Upload a nonempty document of at most 25 MB.")
    ext = Path(filename).suffix.lower()
    if ext not in {".pdf", ".docx", ".txt"}:
        raise ValueError("Only PDF, DOCX and TXT files are supported.")
    try:
        if ext == ".txt":
            text = content.decode("utf-8-sig")
        elif ext == ".pdf":
            text = "\n".join(_extract_pdf_pages(content))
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
        raise ValueError("Document exceeds 500,000 extracted characters. Upload a shorter section.")
    return text


def _extract_pdf_pages(content):
    if not content or len(content) > MAX_FILE_BYTES:
        raise ValueError("Upload a nonempty PDF of at most 25 MB.")
    try:
        reader = PdfReader(io.BytesIO(content))
        if reader.is_encrypted or len(reader.pages) > 200:
            raise ValueError("Use an unencrypted PDF of at most 200 pages.")
        pages = []
        total = 0
        for page in reader.pages:
            text = page.extract_text() or ""
            total += len(text) + 1
            if total > MAX_TEXT_CHARS:
                raise ValueError("Document exceeds 500,000 extracted characters.")
            pages.append(text)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("Unable to read PDF.") from exc
    if len("\n".join(pages).strip()) < 100:
        raise ValueError("Not enough readable text. Scanned PDFs require OCR.")
    return pages


def retrieve_pdf(pages, question, history=()):
    import re
    from collections import Counter
    chunks = [(i, text[j:j+1500]) for i,text in enumerate(pages,1)
              for j in range(0,len(text),1350) if text[j:j+1500].strip()]
    if not chunks:
        return ""
    stop = set("the and what how from this that with about explain please pdf document page pages tell more can you are for was were into does".split())
    def words(text):
        return set(re.findall(r"[a-z0-9]{2,}",text.lower())) - stop
    query = words(question)
    prior = words(" ".join(r['content'] for r in history[-4:] if r['role']=='user'))
    explicit = {int(n) for n in re.findall(r"\bpage\s+(\d+)",question.lower())}
    overview = bool(re.search(r"\b(summary|summarize|overview|summarise)\b",question,re.I)) and not explicit
    if overview or (not query and not explicit):
        indices = sorted({round(i*(len(chunks)-1)/4) for i in range(5)})
        selected = [chunks[i] for i in indices]
    else:
        selected = sorted(chunks,key=lambda c: (1000*(c[0] in explicit)+3*len(query & words(c[1]))+len(prior & words(c[1]))),reverse=True)[:5]
    return "\n\n".join(f"[PDF page {i}]\n{text}" for i,text in selected)


# Isolate untrusted parsers in a bounded child process on Linux (Render).
import subprocess
import os
import sys
import json
from threading import BoundedSemaphore
_parse_slots = BoundedSemaphore(1)

def _isolated_parse(filename, content, pages=False):
    if not content or len(content) > MAX_FILE_BYTES:
        raise ValueError("Upload a nonempty document of at most 25 MB.")
    if not _parse_slots.acquire(blocking=False):
        raise ValueError("Document processing is busy. Try again shortly.")
    try:
        result = subprocess.run([sys.executable, "-m", "backend.services.document_worker", filename, "pages" if pages else "text"], input=content, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=25, check=False, env={k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "SYSTEMROOT") if k in os.environ})
        if result.returncode != 0 or len(result.stdout) > 4_000_000:
            raise ValueError("Document could not be processed within safety limits.")
        data = json.loads(result.stdout)
        if not data.get("ok"):
            raise ValueError(data.get("error", "Unable to read document."))
        return data["value"]
    except (subprocess.TimeoutExpired, OSError, json.JSONDecodeError) as exc:
        raise ValueError("Document processing failed or exceeded the time limit.") from exc
    finally:
        _parse_slots.release()

def extract_document(filename, content):
    return _isolated_parse(filename, content)

def extract_pdf_pages(content):
    return _isolated_parse("document.pdf", content, pages=True)
