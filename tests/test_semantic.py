import unittest
from tools.semantic_benchmark import build
from app.semantic import analyze_semantics, verdict

class TestSemantic(unittest.TestCase):
    def test_exact_quote_comes_from_document(self):
        text = "Массу детали измерили на весах до и после испытания."
        result = analyze_semantics(build(text), lambda _: "YES 2")
        self.assertEqual(result["status"], "evidence")
        self.assertEqual(result["evidence"], {"paragraph": 2, "quote": text})
        self.assertTrue(result["human_review_required"])

    def test_model_cannot_cite_missing_paragraph(self):
        self.assertEqual(verdict("YES 999", [(2, "Текст")]), ("review", None))

    def test_unstructured_model_output_is_not_approval(self):
        self.assertEqual(verdict("Да, всё в порядке", [(2, "Текст")]), ("review", None))

    def test_negative_does_not_invent_quote(self):
        self.assertEqual(verdict("NO", [(2, "Текст")]), ("not_found", None))

    def test_only_selected_section_reaches_model(self):
        seen = []
        analyze_semantics(build("Первый абзац"), lambda p: seen.extend(p) or "NO")
        self.assertEqual(seen, [(2, "Первый абзац")])


class TestHistory(unittest.TestCase):
    def test_only_metadata_is_stored(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from app.history import recent, remember
        with TemporaryDirectory() as d:
            db = Path(d) / "history.sqlite3"
            self.assertEqual(recent(db), [])
            result = analyze_semantics(build("Не сохранять этот текст"), lambda _: "YES 2")
            remember(result, db)
            row = recent(db)[0]
            self.assertEqual(row["rule"], "SEM-01")
            self.assertEqual(row["status"], "evidence")
            self.assertNotIn("quote", row)
            self.assertNotIn("Не сохранять".encode(), db.read_bytes())
