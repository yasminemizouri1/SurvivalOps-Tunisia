import unittest

from app.services.rag_engine import RRF_K, rrf_fuse, tokenize


class TestRrfFuse(unittest.TestCase):
    def test_document_present_dans_les_deux_listes_gagne(self):
        fused = rrf_fuse([["a", "b", "c"], ["b", "d", "a"]])
        self.assertEqual(fused[0][0], "b")

    def test_formule(self):
        fused = rrf_fuse([["a"], ["a"]])
        self.assertAlmostEqual(fused[0][1], 2 / (RRF_K + 1))

    def test_une_seule_liste_garde_l_ordre(self):
        fused = rrf_fuse([["x", "y", "z"]])
        self.assertEqual([doc for doc, _ in fused], ["x", "y", "z"])

    def test_aucune_liste(self):
        self.assertEqual(rrf_fuse([]), [])


class TestTokenize(unittest.TestCase):
    def test_minuscules_ponctuation_et_mots_vides(self):
        self.assertEqual(tokenize("How to Treat Water, with Bleach!"), ["treat", "water", "bleach"])

    def test_texte_vide(self):
        self.assertEqual(tokenize(""), [])


if __name__ == "__main__":
    unittest.main()
