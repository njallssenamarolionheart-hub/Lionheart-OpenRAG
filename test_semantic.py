import unittest
from openrag import Index, Passage
from semantic import cosine, hybrid_search


class SemanticTests(unittest.TestCase):
    def test_cosine(self):
        self.assertAlmostEqual(cosine([1, 0], [1, 0]), 1)
        self.assertAlmostEqual(cosine([1, 0], [0, 1]), 0)
        for a, b in [([0], [1]), ([1], [1, 2]), ([float("nan")], [1])]:
            with self.assertRaises(ValueError):
                cosine(a, b)

    def test_semantic_synonym_and_prefix(self):
        p = Passage("planet.txt", 0, 16, "Saturn has rings")
        q = Passage("tree.txt", 0, 10, "Trees grow")
        def fake(texts, model):
            self.assertEqual(texts[0], "search_query: orbiting bands")
            self.assertEqual(texts[1], "search_document: Saturn has rings")
            return [[1, 0], [1, 0], [0, 1]]
        hits = hybrid_search(Index([p, q]), "orbiting bands", "test", embedder=fake, nomic_prefix=True)
        self.assertEqual([x[0] for x in hits], [p])

    def test_rank_fusion(self):
        p = Passage("a", 0, 4, "tree")
        q = Passage("b", 0, 5, "plant")
        hits = hybrid_search(Index([p, q]), "tree", "test", embedder=lambda t,m:[[1,0],[0.8,0.2],[1,0]])
        self.assertEqual(hits[0][0], p)

    def test_empty_index(self):
        self.assertEqual(hybrid_search(Index([]), "tree", "test"), [])
