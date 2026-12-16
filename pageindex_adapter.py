"""Interoperate with existing PageIndex JSON exports without running a cloud service."""
import json
from pathlib import Path


def read_outline(path):
    """Return (document name, flattened section metadata) from a PageIndex export.

    Page ranges are inclusive and one-based. This is an outline, not PDF evidence.
    Never resolve a document path from an untrusted JSON document name.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    name = data["doc_name"]
    if not isinstance(name, str) or not name:
        raise ValueError("Missing document name")
    sections = []
    def visit(nodes, depth=0):
        if depth > 100 or not isinstance(nodes, list):
            raise ValueError("Invalid outline hierarchy")
        for node in nodes:
            start, end = node["start_index"], node["end_index"]
            if type(start) is not int or type(end) is not int or not 1 <= start <= end:
                raise ValueError("Invalid page range")
            title = node["title"]
            if not isinstance(title, str):
                raise ValueError("Invalid section title")
            sections.append({"title": title, "start_page": start, "end_page": end,
                             "node_id": node.get("node_id"), "depth": depth})
            visit(node.get("nodes", []), depth + 1)
    visit(data["structure"])
    return name, sections
