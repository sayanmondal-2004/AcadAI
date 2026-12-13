"""Resource-limited document parser child; no network isolation is implied."""
import sys
import json
if sys.platform.startswith("linux"):
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (512*1024*1024, 512*1024*1024))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
from backend.services.document_service import _extract_document, _extract_pdf_pages, MAX_FILE_BYTES
try:
    content = sys.stdin.buffer.read(MAX_FILE_BYTES + 1)
    value = _extract_pdf_pages(content) if sys.argv[2] == "pages" else _extract_document(sys.argv[1], content)
    print(json.dumps({"ok": True, "value": value}))
except ValueError as exc:
    print(json.dumps({"ok": False, "error": str(exc)}))
