"""Небольшой smoke benchmark. Синтетика, не метрики приёмки."""
import json
import statistics
import time
from pathlib import Path
from app.engine import analyze, apply_fixes

ROOT=Path(__file__).resolve().parents[1]
EXPECTED={
    "with-issues":{"before":[f"NC-{i:02}" for i in range(1,8)],"after":["NC-01","NC-04","NC-05","NC-06","NC-07"]},
    "clean":{"before":[],"after":[]},
}

def ids(result):
    return sorted(item["rule_id"] for item in result["diagnostics"])

def run():
    report={"scope":"2 синтетических DOCX; сравниваются идентификаторы замечаний. Не подтверждает качество на корпусе заказчика.",
            "runs_per_case":20,"cases":[]}
    for case,expected in EXPECTED.items():
        raw=(ROOT/"samples"/f"{case}.docx").read_bytes()
        times=[]
        for _ in range(report["runs_per_case"]):
            started=time.perf_counter()
            result=analyze(raw)
            times.append((time.perf_counter()-started)*1000)
        _, compared=apply_fixes(raw)
        got={"before":ids(result),"after":ids(compared["after"])}
        report["cases"].append({"case":case,"expected":expected,"actual":got,"expected_matches":got==expected,
                                "median_parse_and_analyze_ms":round(statistics.median(times),2)})
    return report

if __name__=="__main__":
    report=run()
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if not all(c["expected_matches"] for c in report["cases"]):
        raise SystemExit(1)
