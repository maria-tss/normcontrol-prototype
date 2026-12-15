import base64
import hashlib
import io
import unittest
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from docx.enum.section import WD_SECTION
from docx.shared import Mm
from fastapi.testclient import TestClient

from app.engine import InvalidDocument, analyze, apply_fixes, load_document
from app.main import app

ROOT=Path(__file__).resolve().parents[1]
BROKEN=(ROOT/'samples/with-issues.docx').read_bytes()
CLEAN=(ROOT/'samples/clean.docx').read_bytes()
MIME='application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def package_text(raw):
    return [p.text for p in Document(io.BytesIO(raw)).paragraphs]


def package_members(raw):
    with ZipFile(io.BytesIO(raw)) as z:
        return {k:z.read(k) for k in z.namelist() if not k.endswith('/')}


class Tests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)

    def test_bad_labels(self):
        report=analyze(BROKEN)
        self.assertEqual([x['rule_id'] for x in report['diagnostics']], [f'NC-{i:02}' for i in range(1,8)])
        self.assertEqual(report['summary']['fixable'],2)
        self.assertEqual(report['document']['sections'],2)

    def test_clean_labels(self):
        report=analyze(CLEAN)
        self.assertEqual(report['summary']['issues'],0)
        self.assertEqual(report['summary']['evidence'],1)

    def test_nonapplicable_and_numeric_heading(self):
        d=Document()
        s=d.sections[0]
        s.page_width=Mm(210); s.page_height=Mm(297)
        s.left_margin=Mm(30); s.right_margin=Mm(15)
        d.add_heading('3. Заключение',1)
        stream=io.BytesIO()
        d.save(stream)
        result=analyze(stream.getvalue())
        self.assertEqual(result['summary']['skipped'],2)
        self.assertEqual(result['summary']['issues'],0)

    def test_autofix_only_expected(self):
        fixed, v=apply_fixes(BROKEN)
        self.assertEqual([(x['rule_id'],x['location']) for x in v['changes']], [('NC-02','Секция 1'),('NC-03','Секция 2')])
        self.assertEqual(v['before']['issues'],7)
        self.assertEqual(v['after']['summary']['issues'],5)
        self.assertEqual(v['after']['summary']['fixable'],0)
        self.assertEqual(v['original_sha256'], hashlib.sha256(BROKEN).hexdigest())
        self.assertEqual(package_text(BROKEN),package_text(fixed))
        source,target=package_members(BROKEN),package_members(fixed)
        self.assertEqual(source.keys(),target.keys())
        self.assertEqual([k for k in source if source[k]!=target[k]],['word/document.xml'])

    def test_idempotence(self):
        fixed,_=apply_fixes(BROKEN)
        _,again=apply_fixes(fixed)
        self.assertEqual(again['changes'],[])
        self.assertEqual(again['before'],again['after']['summary'])

    def test_invalid_archive(self):
        with self.assertRaises(InvalidDocument):
            load_document(b'not a file')

    def test_empty_or_wrong_extension(self):
        self.assertEqual(self.client.post('/api/analyze',files={'file':('a.pdf',BROKEN,MIME)}).status_code,415)
        self.assertEqual(self.client.post('/api/analyze',files={'file':('a.docx',b'',MIME)}).status_code,413)

    def test_health_profile_demo_and_root(self):
        self.assertEqual(self.client.get('/api/health').json()['status'],'ok')
        self.assertEqual(len(self.client.get('/api/profile').json()['rules']),7)
        self.assertEqual(self.client.get('/api/demo/with-issues.docx').content,BROKEN)
        self.assertIn('NormControl',self.client.get('/').text)

    def test_http_analyze_fix_and_recheck(self):
        first=self.client.post('/api/analyze',files={'file':('отчёт.docx',BROKEN,MIME)})
        self.assertEqual(first.status_code,200)
        self.assertEqual(first.json()['summary']['issues'],7)
        r=self.client.post('/api/fix',files={'file':('отчёт.docx',BROKEN,MIME)})
        self.assertEqual(r.status_code,200)
        payload=r.json()
        corrected=base64.b64decode(payload['document_b64'])
        self.assertEqual(package_text(corrected), package_text(BROKEN))
        second=self.client.post('/api/analyze',files={'file':(payload['filename'],corrected,MIME)})
        self.assertEqual(second.json()['summary']['issues'],5)

    def test_bad_docx_http(self):
        self.assertEqual(self.client.post('/api/analyze',files={'file':('broken.docx',b'bad',MIME)}).status_code,422)


if __name__=='__main__':
    unittest.main()
