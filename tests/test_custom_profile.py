import base64
import io
import json
from pathlib import Path
import unittest

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from fastapi.testclient import TestClient

from app.custom_profile import resolve_imported, ProfileError
from app.engine import analyze
from app.main import app

ROOT = Path(__file__).resolve().parents[1]
A = (ROOT / "profiles/custom-a.json").read_text()
B = (ROOT / "profiles/custom-b.json").read_text()
DOC = (ROOT / "samples/with-issues.docx").read_bytes()
client = TestClient(app)

def run(route, profile, **fields):
    return client.post("/api/custom/"+route, data={"profile": profile, **fields},
                       files={"file": ("sample.docx",DOC)})

class TestCustomProfiles(unittest.TestCase):
    def test_examples_check_same_file_differently(self):
        a,b = [run("analyze", p).json() for p in (A,B)]
        self.assertEqual(a["profile"]["id"],"demo-a")
        self.assertEqual(b["profile"]["id"],"demo-b")
        self.assertEqual(a["sha256"],b["sha256"])
        self.assertEqual([x["rule_id"] for x in a["diagnostics"]],["A-01","A-02"])
        self.assertEqual([x["rule_id"] for x in b["diagnostics"]],["B-03","B-04"])
        self.assertEqual(b["summary"]["fixable"],0)
        self.assertEqual(b["diagnostics"][0]["location"],"Таблица 1")
        self.assertEqual(b["diagnostics"][0]["clause"],"2.1")

    def test_ab_keeps_original_and_a_repairs_only_margins(self):
        a=run("analyze",A).json()
        response=run("fix",A,ruleset_id=a["resolution"]["ruleset_id"])
        self.assertEqual(response.status_code,200)
        fixed=response.json()
        self.assertEqual((fixed["before"]["issues"],fixed["after"]["summary"]["issues"]),(2,0))
        self.assertEqual(fixed["original_sha256"],a["sha256"])
        orig=Document(io.BytesIO(DOC))
        changed=Document(io.BytesIO(base64.b64decode(fixed["document_b64"])))
        self.assertEqual([p.text for p in orig.paragraphs],[p.text for p in changed.paragraphs])
        self.assertEqual([c.text for c in orig.tables[0].rows[0].cells],[c.text for c in changed.tables[0].rows[0].cells])

    def test_stale_preview_and_version(self):
        a=run("analyze",A).json()["resolution"]["ruleset_id"]
        self.assertEqual(run("fix",B,ruleset_id=a).status_code,409)
        updated=json.loads(A);updated["version"]="1.1"
        self.assertEqual(run("fix",json.dumps(updated),ruleset_id=a).status_code,409)

    def test_unknown_and_illegal_autofix(self):
        for kind in ("invented","table_columns"):
            obj=json.loads(A);obj["rules"]=[{"id":"X","title":"Проверка","clause":"1",
                                           "kind":kind,"columns":2,"fixable":True}]
            with self.assertRaises(ProfileError):
                resolve_imported(json.dumps(obj))

    def test_reject_duplicate_keys_ids_targets(self):
        with self.assertRaises(ProfileError):
            resolve_imported('{"id":"first","id":"second"}')
        for change in (None,"Other"):
            obj=json.loads(A); extra={**obj["rules"][0]}
            if change:
                extra["id"]=change
            obj["rules"].append(extra)
            with self.assertRaises(ProfileError):
                resolve_imported(json.dumps(obj))

    def test_reject_bad_json_unknown_keys_and_excess_size(self):
        for raw in ("{broken"," "*65537,json.dumps({**json.loads(A),"misc":42})):
            self.assertEqual(client.post("/api/custom/validate",data={"profile":raw}).status_code,422)

    def test_no_table_is_skipped(self):
        doc=Document()
        doc.add_paragraph("Нет таблиц.")
        buf=io.BytesIO();doc.save(buf)
        result=analyze(buf.getvalue(),resolution=resolve_imported(B))
        states={c["rule_id"]:c["status"] for c in result["checks"]}
        self.assertEqual((states["B-03"],states["B-04"]),("skipped","skipped"))

    def test_repeated_header_true_and_false(self):
        for value,expected in [("1","passed"),("0","issues")]:
            doc=Document(); t=doc.add_table(rows=2,cols=3)
            header=OxmlElement("w:tblHeader");header.set(qn("w:val"),value)
            t.rows[0]._tr.get_or_add_trPr().append(header)
            buf=io.BytesIO();doc.save(buf)
            result=analyze(buf.getvalue(),resolution=resolve_imported(B))
            states={c["rule_id"]:c["status"] for c in result["checks"]}
            self.assertEqual(states["B-03"],"passed")
            self.assertEqual(states["B-04"],expected)

    def test_profile_not_stored_between_requests(self):
        for expected, raw in [("Демо A · оформление", A),("Демо B · табличная форма", B),("Демо A · оформление", A)]:
            reply=client.post("/api/custom/validate",data={"profile":raw})
            self.assertEqual(reply.json()["title"],expected)

    def test_reject_bad_document(self):
        r=client.post("/api/custom/analyze",data={"profile":A},files={"file":("test.docx",b"not a zip")})
        self.assertEqual(r.status_code,422)
