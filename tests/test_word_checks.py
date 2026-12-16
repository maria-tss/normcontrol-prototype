import io
from pathlib import Path
import unittest

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from fastapi.testclient import TestClient

from app.custom_profile import resolve_imported
from app.engine import analyze
from app.main import app
from app.word_checks import first_line_indent, line_spacing, list_numbering

ROOT=Path(__file__).resolve().parents[1]
PROFILE=(ROOT/"profiles/custom-word.json").read_text()


class TestWordChecks(unittest.TestCase):
    def inherited_style(self):
        d=Document()
        base=d.styles.add_style("Base revision",WD_STYLE_TYPE.PARAGRAPH)
        base.paragraph_format.line_spacing=1.5
        base.paragraph_format.first_line_indent=Mm(12.5)
        inherited=d.styles.add_style("Derived revision",WD_STYLE_TYPE.PARAGRAPH)
        inherited.base_style=base
        return d,d.add_paragraph("Проверка наследования",style=inherited)

    def test_inheritance_uses_based_on(self):
        d,p=self.inherited_style()
        self.assertEqual(line_spacing(p,d).number,1.5)
        self.assertIn("Base revision",line_spacing(p,d).source)
        self.assertAlmostEqual(first_line_indent(p,d).number,12.5,places=1)

    def test_direct_spacing_and_indent_override_style(self):
        d,p=self.inherited_style()
        p.paragraph_format.line_spacing=1.0
        p.paragraph_format.first_line_indent=Mm(0)
        self.assertEqual(line_spacing(p,d).number,1.0)
        self.assertEqual(line_spacing(p,d).source,"напрямую")
        self.assertEqual(first_line_indent(p,d).number,0)

    def test_exact_points_are_not_line_multiple(self):
        d,p=self.inherited_style()
        p.paragraph_format.line_spacing=Pt(12)
        self.assertEqual((line_spacing(p,d).mode,line_spacing(p,d).number),("exact",12))

    def test_spacing_before_does_not_replace_line_setting(self):
        d,p=self.inherited_style()
        p.paragraph_format.space_before=Pt(12)
        self.assertEqual(line_spacing(p,d).number,1.5)

    def test_numbering_works_for_style_only(self):
        d=Document();p=d.add_paragraph("Список",style="List Number")
        n=list_numbering(p,d)
        self.assertTrue(n.enabled);self.assertIsNone(n.problem)

    def test_number_zero_explicitly_turns_numbering_off(self):
        d=Document();p=d.add_paragraph("Не список",style="List Number")
        p._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val=0
        self.assertFalse(list_numbering(p,d).enabled)

    def test_chars_and_hanging(self):
        d,p=self.inherited_style()
        ind=p._p.get_or_add_pPr().get_or_add_ind()
        ind.set(qn("w:firstLineChars"),"200")
        self.assertEqual(first_line_indent(p,d).mode,"characters")
        self.assertIsNone(first_line_indent(p,d).number)
        del ind.attrib[qn("w:firstLineChars")]
        p.paragraph_format.first_line_indent=Mm(-6)
        self.assertAlmostEqual(first_line_indent(p,d).number,-6,places=1)

    def test_unknown_abstract_number(self):
        d=Document();p=d.add_paragraph("Список",style="List Number")
        root=d.part.numbering_part.element
        n=list_numbering(p,d)
        num=next(e for e in root.findall(qn("w:num")) if e.get(qn("w:numId"))==str(n.num_id))
        num.find(qn("w:abstractNumId")).set(qn("w:val"),"999")
        self.assertIn("abstractNumId=999",list_numbering(p,d).problem)

    def test_fixture_reports_expected_word_issues_and_never_fixes_them(self):
        raw=(ROOT/"samples/word-structure.docx").read_bytes()
        result=analyze(raw,resolution=resolve_imported(PROFILE))
        found=[(x["rule_id"],x["location"]) for x in result["diagnostics"]]
        self.assertIn(("C-01","Абзац 4"),found)
        self.assertIn(("C-02","Абзац 3"),found)
        self.assertIn(("C-03","Абзац 3"),found)
        self.assertIn(("C-04","Список, абзац 6"),found)
        self.assertNotIn(("C-02","Абзац 2"),found)
        self.assertFalse(result["summary"]["fixable"])
        self.assertEqual(len(found),6)

    def test_word_demo_round_trip_through_http(self):
        cli=TestClient(app)
        r=cli.get("/api/custom/word-demo.docx")
        self.assertTrue(r.is_success)
        p=cli.get("/api/custom/example/word")
        self.assertTrue(p.is_success)
        found=cli.post("/api/custom/analyze",data={"profile":p.text},files={"file":("demo.docx",r.content)})
        self.assertEqual(found.json()["summary"]["issues"],6)
