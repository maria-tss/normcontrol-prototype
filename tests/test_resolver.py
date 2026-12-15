import base64
import io
import unittest
from pathlib import Path
from unittest.mock import patch

from docx import Document
from docx.shared import Mm
from fastapi.testclient import TestClient

from app.engine import analyze, apply_fixes
from app.main import app
from app.resolver import resolve, SCENARIOS
from app.safety import compare_packages, findings_not_worse, UnsafeCorrection

RAW=(Path(__file__).resolve().parents[1]/"samples/with-issues.docx").read_bytes()
DOCX="application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def fields(data):
    doc=Document(io.BytesIO(data))
    return [(round(s.left_margin.mm),round(s.right_margin.mm),round(s.top_margin.mm)) for s in doc.sections]


class ResolverTests(unittest.TestCase):
    def test_base_rules_unchanged(self):
        r=resolve("base")
        self.assertEqual((r["source_count"],r["effective_count"],r["merged_count"],len(r["conflicts"])),(1,7,0,0))

    def test_merge_records_both_sources_and_inherits_new_rule(self):
        r=resolve("aligned")
        self.assertEqual((r["source_count"],r["effective_count"],r["merged_count"]),(2,8,1))
        x=next(e for e in r["entries"] if e["rule_id"]=="NC-02")
        self.assertEqual(x["status"],"merged")
        self.assertEqual([s["value"] for s in x["sources"]],["30 мм","30 мм"])
        self.assertEqual([s["clause"] for s in x["sources"]],["1.2","2.1"])
        result=analyze(RAW,scenario="aligned")
        self.assertEqual(len([d for d in result["diagnostics"] if d["rule_id"]=="NC-08"]),2)
        fixed,report=apply_fixes(RAW,scenario="aligned")
        self.assertEqual(fields(fixed),[(30,15,20),(30,15,20)])
        self.assertEqual(len(report["changes"]),4)

    def test_conflict_blocks_the_key_not_the_entire_file(self):
        r=resolve("conflict")
        c=r["conflicts"][0]
        self.assertEqual((c["rule_id"],c["fixable"]),("NC-02",False))
        self.assertEqual([s["value"] for s in c["sources"]],["30 мм","25 мм"])
        self.assertTrue(all(x["id"]!="NC-02" for x in r["rules"]))
        original=analyze(RAW,scenario="conflict")
        self.assertEqual(next(x for x in original["checks"] if x["rule_id"]=="NC-02")["status"],"blocked")
        fixed,out=apply_fixes(RAW,scenario="conflict")
        self.assertEqual(fields(fixed),[(22,15,25),(30,15,25)])
        self.assertEqual([c["rule_id"] for c in out["changes"]],["NC-03"])
        after=out["after"]
        self.assertEqual((out["before"]["issues"],after["summary"]["issues"]),(6,5))
        self.assertEqual(after["summary"]["blocked"],1)
        self.assertEqual(after["resolution"]["ruleset_id"],original["resolution"]["ruleset_id"])

    def test_same_constraint_does_not_override_source_fix_policy(self):
        from copy import deepcopy
        cfg=deepcopy(SCENARIOS["aligned"])
        cfg["layers"][0]["rules"][0]["fixable"]=False
        with patch.dict(SCENARIOS,{"aligned":cfg}):
            r=resolve("aligned")
            self.assertFalse(next(x for x in r["rules"] if x["id"]=="NC-02")["fixable"])
            fixed,v=apply_fixes(RAW,scenario="aligned")
            self.assertEqual(fields(fixed)[0][0],22)
            self.assertNotIn("NC-02",[c["rule_id"] for c in v["changes"]])

    def test_ruleset_hash_is_stable_and_changes_with_scenario(self):
        self.assertEqual(resolve("base")["ruleset_id"],resolve("base")["ruleset_id"])
        self.assertEqual(len({resolve(s)["ruleset_id"] for s in ("base","aligned","conflict")}),3)

    def test_safety_gate_rejects_unexpected_text_change(self):
        fixed,_=apply_fixes(RAW,scenario="conflict")
        doc=Document(io.BytesIO(fixed))
        doc.paragraphs[1].text="Unexpected change"
        out=io.BytesIO()
        doc.save(out)
        with self.assertRaises(UnsafeCorrection):
            compare_packages(RAW,out.getvalue(),{(2,"right_margin"):Mm(15).twips})

    def test_safety_gate_rejects_same_field_in_unapproved_section(self):
        fixed,_=apply_fixes(RAW,scenario="conflict")
        doc=Document(io.BytesIO(fixed))
        doc.sections[0].right_margin=Mm(20)
        out=io.BytesIO()
        doc.save(out)
        with self.assertRaises(UnsafeCorrection):
            compare_packages(RAW,out.getvalue(),{(2,"right_margin"):Mm(15).twips})

    def test_safety_gate_rejects_new_finding(self):
        before=analyze(RAW,scenario="conflict")
        after=analyze(RAW,scenario="conflict")
        after["diagnostics"][0]["location"]="другая секция"
        with self.assertRaises(UnsafeCorrection):
            findings_not_worse(before,after)

    def test_api_uses_selected_ruleset_and_rejects_stale_preview(self):
        client=TestClient(app)
        self.assertEqual(client.get("/api/ruleset?scenario=nope").status_code,422)
        pinned=client.get("/api/ruleset?scenario=conflict").json()["ruleset_id"]
        wrong=client.post("/api/fix?scenario=conflict&ruleset_id=old",files={"file":("a.docx",RAW,DOCX)})
        self.assertEqual(wrong.status_code,409)
        out=client.post("/api/fix?scenario=conflict&ruleset_id="+pinned,files={"file":("a.docx",RAW,DOCX)})
        self.assertEqual(out.status_code,200)
        result=out.json()
        self.assertEqual(result["after"]["resolution"]["ruleset_id"],pinned)
        self.assertEqual(fields(base64.b64decode(result["document_b64"]))[0][0],22)
        self.assertEqual(result["after"]["summary"]["blocked"],1)


if __name__=="__main__":
    unittest.main()
