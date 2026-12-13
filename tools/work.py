"""Work tools: read documents and save drafts (notes, emails, memos, quizzes)."""
import re
from datetime import datetime
from pathlib import Path

import config
from tools import tool


@tool("Read the text of a document so you can summarise or answer questions about it. "
      "Works with .txt, .md, .docx and .pdf. Use a full path (find it with search_files).",
      path=("string", "Full path to the document"))
def read_document(path, max_chars=15000):
    p = Path(path)
    if not p.exists():
        return f"File not found: {path}"
    ext = p.suffix.lower()
    if ext == ".docx":
        from docx import Document
        doc = Document(str(p))
        parts = [para.text for para in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text for c in row.cells))
        text = "\n".join(parts)
    elif ext == ".pdf":
        from pypdf import PdfReader
        text = "\n".join((page.extract_text() or "") for page in PdfReader(str(p)).pages)
    elif ext in (".txt", ".md", ".csv", ".srt", ".json"):
        text = p.read_text(encoding="utf-8", errors="replace")
    else:
        return f"I can't read {ext} files yet."
    text = text.strip()
    if not text:
        return "The document has no readable text (it may be a scanned image)."
    if len(text) > max_chars:
        text = text[:max_chars] + f"\n\n[...cut: document has {len(text)} characters]"
    return text


def _safe_name(title):
    name = re.sub(r"[^\w\s.-]", "", title).strip()[:80] or "Note"
    return name


@tool("Save a written piece (email draft, office note, memo, study quiz, summary) as a Word "
      "document or text file in Documents\\Jarvis, and open it for the user.",
      title=("string", "Short title, used as the file name"),
      content=("string", "The full text. Use blank lines between paragraphs; lines starting "
                         "with '# ' become headings in Word."),
      file_type=("string", "'docx' (default) or 'txt'", False))
def save_document(title, content, file_type="docx"):
    config.NOTES_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d")
    base = config.NOTES_DIR / f"{stamp} {_safe_name(title)}"
    if file_type == "txt":
        path = base.with_suffix(".txt")
        path.write_text(content, encoding="utf-8")
    else:
        from docx import Document
        doc = Document()
        doc.add_heading(title, level=1)
        for block in content.split("\n\n"):
            block = block.strip()
            if not block:
                continue
            if block.startswith("# "):
                doc.add_heading(block[2:].strip(), level=2)
            else:
                doc.add_paragraph(block)
        path = base.with_suffix(".docx")
        doc.save(str(path))
    try:
        from tools.pc import open_file
        open_file(str(path))
    except Exception:
        pass
    return f"Saved to {path}"
