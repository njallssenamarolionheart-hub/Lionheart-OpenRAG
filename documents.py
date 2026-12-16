"""Local document extraction. Optional dependencies are imported only when needed."""
import csv
from pathlib import Path

SUPPORTED = {".txt", ".md", ".csv", ".pdf", ".docx", ".xlsx"}


def extract(path):
    """Yield (source suffix, extracted text); never execute macros or formulas."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext in {".txt", ".md"}:
        yield "", path.read_text(encoding="utf-8")
    elif ext == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            yield "", "\n".join(" | ".join(row) for row in csv.reader(handle))
    elif ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(path)
        for i, page in enumerate(reader.pages, 1):
            yield f"#page={i}", page.extract_text() or ""
    elif ext == ".docx":
        from docx import Document
        doc = Document(path)
        paragraphs = [p.text for p in doc.paragraphs]
        tables = [" | ".join(cell.text for cell in row.cells) for table in doc.tables for row in table.rows]
        yield "", "\n".join(paragraphs + tables)
    elif ext == ".xlsx":
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            for sheet in book.worksheets:
                text = "\n".join(" | ".join("" if v is None else str(v) for v in row)
                                 for row in sheet.iter_rows(values_only=True))
                yield f"#sheet={sheet.title}", text
        finally:
            book.close()
    else:
        raise ValueError("Unsupported document type")
