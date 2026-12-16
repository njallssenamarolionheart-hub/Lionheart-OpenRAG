import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from documents import extract
from openrag import load_passages, Index, Passage
from pageindex_adapter import read_outline


class DocumentTests(unittest.TestCase):
    def test_csv(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "a.csv"
            p.write_text("name,value\nSaturn,6\n", encoding="utf-8")
            self.assertIn("Saturn | 6", list(extract(p))[0][1])
            self.assertEqual(Index(load_passages(directory)).search("Saturn")[0][0].source, "a.csv")

    @unittest.skipUnless(importlib.util.find_spec("docx"), "optional python-docx not installed")
    def test_docx(self):
        from docx import Document
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.docx"
            doc = Document()
            doc.add_paragraph("Document evidence")
            doc.save(p)
            self.assertIn("Document evidence", list(extract(p))[0][1])

    @unittest.skipUnless(importlib.util.find_spec("openpyxl"), "optional openpyxl not installed")
    def test_xlsx(self):
        from openpyxl import Workbook
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.xlsx"
            book = Workbook()
            book.active.title = "Budget"
            book.active.append(["Revenue", 123])
            book.save(p)
            self.assertEqual(list(extract(p)), [("#sheet=Budget", "Revenue | 123")])

    @unittest.skipUnless(importlib.util.find_spec("pypdf"), "optional pypdf not installed")
    def test_blank_pdf(self):
        from pypdf import PdfWriter
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=100, height=100)
            writer.write(p)
            self.assertEqual(list(extract(p)), [("#page=1", "")])

    def test_pageindex(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "index.json"
            p.write_text(json.dumps({"doc_name": "a.pdf", "structure": [
                {"title": "Parent", "start_index": 1, "end_index": 3, "nodes": [
                    {"title": "Child", "start_index": 2, "end_index": 3}]}]}))
            name, sections = read_outline(p)
            self.assertEqual(name, "a.pdf")
            self.assertEqual([n["depth"] for n in sections], [0, 1])
            self.assertEqual(sections[1]["start_page"], 2)

    @unittest.skipUnless(importlib.util.find_spec("haystack"), "optional Haystack not installed")
    def test_haystack(self):
        from haystack_adapter import haystack_search
        hits = haystack_search([Passage("a", 0, 6, "Saturn"), Passage("b", 0, 5, "Earth")], "Saturn", 1)
        self.assertEqual(hits[0][0].source, "a")
