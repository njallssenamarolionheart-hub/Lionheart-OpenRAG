import tempfile
import unittest
import json
from unittest.mock import patch, MagicMock
from pathlib import Path
from openrag import Index, Passage, load_passages, tokenize, generate


class OpenRAGTests(unittest.TestCase):
    def test_tokenization(self):
        self.assertEqual(tokenize("Hello, WORLD!"), ["hello", "world"])

    def test_retrieval(self):
        passages = [Passage("space.txt", 0, 16, "Saturn has rings"), Passage("plants.txt", 0, 12, "Trees grow")]
        results = Index(passages).search("Saturn rings")
        self.assertEqual(results[0][0].source, "space.txt")
        self.assertGreater(results[0][1], 0)

    def test_no_match(self):
        self.assertEqual(Index([]).search("anything"), [])
        self.assertEqual(Index([Passage("a", 0, 4, "tree")]).search("ocean"), [])
        self.assertEqual(generate("question", [], "unused"), "No matching evidence found.")

    def test_chunk_offsets_and_file_types(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            text = "abcdefghijklmnop"
            (root / "a.md").write_text(text, encoding="utf-8")
            (root / "ignored.bin").write_text("ignore", encoding="utf-8")
            chunks = load_passages(root, size=8, overlap=2)
            self.assertEqual([p.start for p in chunks], [0, 6, 12])
            for p in chunks:
                self.assertEqual(p.source, "a.md")
                self.assertEqual(p.text, text[p.start:p.end])

    def test_local_generation_backends(self):
        hits = [(Passage("sample.txt", 0, 4, "tree"), 1.0)]
        for backend, url, response in [
            ("lmstudio", "http://127.0.0.1:1234/v1/chat/completions", {"choices": [{"message": {"content": "Tree [1]"}}]}),
            ("ollama", "http://127.0.0.1:11434/api/chat", {"message": {"content": "Tree [1]"}}),
        ]:
            with self.subTest(backend=backend), patch("openrag.urllib.request.build_opener") as factory:
                handle = MagicMock()
                handle.read.return_value = json.dumps(response)
                factory.return_value.open.return_value.__enter__.return_value = handle
                self.assertEqual(generate("What?", hits, "local-model", backend), "Tree [1]")
                request = factory.return_value.open.call_args.args[0]
                self.assertEqual(request.full_url, url)
                self.assertEqual(json.loads(request.data)["model"], "local-model")

    def test_invalid_backend(self):
        with self.assertRaises(ValueError):
            generate("question", [], "unused", "cloud")

    def test_invalid_parameters(self):
        with self.assertRaises(ValueError):
            load_passages(".", size=10, overlap=10)
        with self.assertRaises(ValueError):
            Index([]).search("x", 0)


if __name__ == "__main__":
    unittest.main()
