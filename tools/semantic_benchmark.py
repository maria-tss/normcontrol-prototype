"""Reproduce the result on eight manually labelled synthetic examples."""
import io
import json
from pathlib import Path
import platform
import importlib.metadata
import subprocess
from statistics import median

from docx import Document
from app.semantic import analyze_semantics, ROOT, selected_model, RULES


def build(text, check="method"):
    doc = Document()
    doc.add_heading(RULES[check]["section"].capitalize(), level=1)
    doc.add_paragraph(text)
    doc.add_heading("Заключение", level=1)
    doc.add_paragraph("Сведения о методике вне проверяемого раздела не учитываются.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def main():
    dataset = json.loads((ROOT / "samples/semantic-eval.json").read_text())
    rows = []
    for case in dataset:
        source = build(case["text"], case["check"])
        result = analyze_semantics(source, check=case["check"])
        rows.append({"id": case["id"], "check": case["check"], "expected": case["label"], "status": result["status"],
                     "evidence": result["evidence"], "ms": result["elapsed_ms"]})
        if case["id"] in {"method", "no-method"}:
            (ROOT / f"samples/semantic-{case['id']}.docx").write_bytes(source)
    for key, positive in (("report", True), ("bare", False)):
        doc = Document()
        doc.add_heading("Испытания", level=1)
        if positive:
            doc.add_paragraph("Герметичность корпуса проверяли погружением в воду и подачей воздуха через штуцер. Утечку измеряли расходомером.")
            doc.add_paragraph("Образец выдерживали в воде 2 минуты под давлением 15 кПа.")
            doc.add_paragraph("Измеренная утечка составила 0,7 мл/мин.")
        else:
            doc.add_paragraph("Работы завершены. Методику можно уточнить у испытателя. Испытатели пришли в 9 часов.")
        doc.add_heading("Заключение", level=1)
        doc.add_paragraph("Утечка 0,7 мл/мин ниже предела 1,0 мл/мин, поэтому образец удовлетворяет требованию." if positive else "Комиссия признала изделие соответствующим требованиям.")
        doc.save(ROOT / f"samples/semantic-{key}.docx")
    tp = sum(r["expected"] and r["status"]=="evidence" for r in rows)
    fp = sum(not r["expected"] and r["status"]=="evidence" for r in rows)
    fn = sum(r["expected"] and r["status"]!="evidence" for r in rows)
    tn = sum(not r["expected"] and r["status"]=="not_found" for r in rows)
    p = tp/(tp+fp) if tp+fp else 0
    recall = tp/(tp+fn) if tp+fn else 0
    try:
        memory = int(subprocess.check_output(["sysctl","-n","hw.memsize"], text=True).strip())
    except (OSError,ValueError,subprocess.CalledProcessError):
        memory = None
    outcome={"scope":"8 вручную размеченных синтетических примеров; не экспертный корпус заказчика",
             "model":selected_model()[1], "dataset":"samples/semantic-eval.json",
             "hardware":{"machine":platform.machine(),"system":platform.system(),"total_ram_bytes":memory},
             "configuration":{"mlx_lm":importlib.metadata.version("mlx-lm"),"decode":"greedy",
                              "max_tokens":14,"elapsed_includes_model_load":True},
             "metrics":{"tp":tp,"fp":fp,"fn":fn,"tn":tn,"abstentions":sum(r["status"]=="review" for r in rows),
                        "precision":p,"recall":recall,"f1":2*p*recall/(p+recall) if p+recall else 0,
                        "median_ms":round(median(r["ms"] for r in rows))},
             "results":rows}
    (ROOT/"docs/semantic-benchmark.json").write_text(json.dumps(outcome,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({"metrics":outcome["metrics"],"cases":[(r["id"],r["status"],r["ms"]) for r in rows]},ensure_ascii=False))


if __name__=="__main__":
    main()
