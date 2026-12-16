"""Независимое ядро проверки DOCX по явному демонстрационному профилю."""
from __future__ import annotations

import hashlib
import io
import re
import time
from zipfile import BadZipFile, ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Mm

from app.resolver import PROFILE, public_resolution, resolve
from app.safety import AUTO_FIELDS, compare_packages, findings_not_worse
MAX_FILE = 12 * 1024 * 1024
MAX_EXPANDED = 80 * 1024 * 1024
MAX_PARTS = 1500
TOLERANCE = 0.1
CAPTION = re.compile(r"^рисунок\s+\d+(?:[.-]\d+)*\s*[-–—:]\s*\S", re.I)


class InvalidDocument(ValueError):
    """Файл нельзя безопасно обработать как поддерживаемый DOCX."""


def load_document(raw: bytes):
    if not raw or len(raw) > MAX_FILE:
        raise InvalidDocument("Файл пустой или больше 12 МБ.")
    try:
        with ZipFile(io.BytesIO(raw)) as archive:
            parts = archive.infolist()
            if len(parts) > MAX_PARTS or sum(p.file_size for p in parts) > MAX_EXPANDED:
                raise InvalidDocument("Внутренний объём DOCX слишком большой.")
            names = archive.namelist()
            if len(set(names)) != len(names):
                raise InvalidDocument("В DOCX есть дублирующиеся внутренние компоненты.")
            if not {"[Content_Types].xml", "word/document.xml"} <= set(names):
                raise InvalidDocument("Не найден обязательный компонент DOCX.")
            if any(name.lower().endswith("vbaproject.bin") for name in names):
                raise InvalidDocument("Документы с макросами не поддерживаются.")
        return Document(io.BytesIO(raw))
    except InvalidDocument:
        raise
    except Exception as exc:
        raise InvalidDocument("Не удалось открыть файл как DOCX.") from exc


def norm(text: str) -> str:
    return " ".join(text.casefold().replace("ё", "е").split()).strip(" .:;–—-")


def norm_heading(text: str) -> str:
    return norm(re.sub(r"^\s*\d+(?:\.\d+)*(?:[.)])?\s+", "", text))


def heading_level(paragraph):
    ppr = paragraph._p.pPr
    direct = ppr.find(qn("w:outlineLvl")) if ppr is not None else None
    if direct is not None:
        value = direct.get(qn("w:val"), "")
        if value.isdigit() and int(value) < 9:
            return int(value) + 1
        if value == "9":
            return None
    style = paragraph.style
    seen = set()
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        match = re.fullmatch(r"(?:heading|заголовок)\s*([1-9])", style.name.lower())
        if match:
            return int(match[1])
        props = style.element.find(qn("w:pPr"))
        level = props.find(qn("w:outlineLvl")) if props is not None else None
        if level is not None:
            value = level.get(qn("w:val"), "")
            if value.isdigit() and int(value) < 9:
                return int(value) + 1
            if value == "9":
                return None
        style = style.base_style
    return None


def mm(value):
    return round(value.mm, 2) if value is not None else None


def expected_mm(actual, expected):
    return actual is not None and abs(actual - expected) <= TOLERANCE


def find_evidence(text):
    """Лексическая подсказка, а не утверждение о смысле и не LLM."""
    detected = []
    normalized = norm(text)
    if re.search(r"\b(?:методик\w*|метод\w*|процедур\w*|порядок)\b", normalized):
        detected.append("методика")
    if re.search(r"\b(?:результат\w*|измерен\w*|наблюден\w*)\b", normalized):
        detected.append("результаты")
    return detected


def inspect_document(doc, filename="document.docx", resolution=None):
    resolution = resolution if resolution is not None else resolve()
    started = time.perf_counter()
    paragraphs = doc.paragraphs
    headings = [(i, heading_level(p), p.text.strip()) for i, p in enumerate(paragraphs, 1)]
    headings = [(i, level, title) for i, level, title in headings if level is not None and title]
    sections = list(doc.sections)
    diagnostics, checks = [], []
    def add(rule, location, expected, actual, *, kind="violation", excerpt=None):
        diagnostics.append({
            "id": f"{rule['id']}-{len(diagnostics)+1:03}", "rule_id": rule["id"], "title": rule["title"],
            "clause": rule["clause"], "source": rule["sources"][0]["source"], "category": rule["category"],
            "sources": rule["sources"],
            "location": location, "expected": expected, "actual": actual, "severity": rule["severity"],
            "fixable": rule["fixable"] and kind == "violation", "kind": kind, "excerpt": excerpt,
        })
    from app.word_checks import ordinary_paragraphs, line_spacing, first_line_indent, list_numbering
    body = None
    for rule in resolution["rules"]:
        before = len(diagnostics)
        kind = rule["kind"]
        applicable = True
        if kind == "page":
            for i, section in enumerate(sections, 1):
                dims = (mm(section.page_width), mm(section.page_height))
                if not all(expected_mm(a,b) for a,b in zip(dims,(rule["width"],rule["height"]))):
                    add(rule, f"Секция {i}", f'{rule["width"]} × {rule["height"]} мм',
                        " × ".join("не задано" if x is None else f"{x:g}" for x in dims) + " мм")
        elif kind == "margin":
            for i, section in enumerate(sections, 1):
                val = mm(getattr(section, rule["field"]))
                if not expected_mm(val,rule["mm"]):
                    add(rule,f"Секция {i}",f'{rule["mm"]} мм',"Не задано" if val is None else f"{val:g} мм")
        elif kind == "heading":
            if not any(norm_heading(h[2]) == norm_heading(rule["text"]) for h in headings):
                add(rule,"Структура документа",f'Раздел «{rule["text"]}» со стилем заголовка',"Раздел не найден")
        elif kind == "duplicate_heading":
            seen = {}
            for i, level, title in headings:
                key = (level, norm_heading(title))
                if key in seen:
                    add(rule,f"Абзац {i}","Уникальный заголовок этого уровня",
                        f"Первое вхождение: абзац {seen[key]}",excerpt=title)
                else:
                    seen[key] = i
        elif kind == "figure_caption":
            found = [i for i,p in enumerate(paragraphs,1) if p._p.xpath(".//w:drawing")]
            applicable = bool(found)
            for i in found:
                following = next((p.text.strip() for p in paragraphs[i:i+2] if p.text.strip()), "")
                if not CAPTION.match(following):
                    add(rule,f"Рисунок в абзаце {i}","Подпись вида «Рисунок 1 — Название»",
                        following or "Подпись не найдена",excerpt=following or None)
        elif kind == "table_columns":
            applicable = bool(doc.tables)
            for i, table in enumerate(doc.tables, 1):
                count = len(table.columns)
                if count != rule["columns"]:
                    add(rule, f"Таблица {i}", f'Столбцов по сетке Word: {rule["columns"]}',
                        f"Столбцов по сетке Word: {count}")
        elif kind == "table_header_row":
            applicable = bool(doc.tables)
            for i, table in enumerate(doc.tables, 1):
                header = table.rows[0]._tr.xpath("./w:trPr/w:tblHeader") if table.rows else []
                if not header or header[0].get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}val", "1") in {"0", "false", "off"}:
                    add(rule, f"Таблица {i}, строка 1", "Первая строка помечена как повторяемый заголовок",
                        "Флаг повторяемого заголовка отсутствует или отключён")
        elif kind in {"body_style","body_spacing","body_first_line"}:
            if body is None:
                body = list(ordinary_paragraphs(doc, heading_level, CAPTION))
            applicable = bool(body)
            for i, p in body:
                place=f"Абзац {i}"
                if kind=="body_style":
                    actual=p.style.name if p.style else "Не удалось определить стиль"
                    if actual.casefold()!=rule["style"].casefold():
                        add(rule,place,rule["style"],actual,excerpt=p.text[:120])
                elif kind=="body_spacing":
                    effective=line_spacing(p,doc)
                    wanted=f'{rule["multiple"]:g} строки'
                    if effective.number is None:
                        add(rule,place,wanted,f"Не удалось определить интервал ({effective.source})",
                            kind="manual_review",excerpt=p.text[:120])
                    elif effective.mode!="multiple" or abs(effective.number-rule["multiple"])>0.015:
                        detail=f"{effective.number:g} строки" if effective.mode=="multiple" else (
                            f"{effective.number:g} пт ({'точно' if effective.mode=='exact' else 'не менее'})")
                        add(rule,place,wanted,f"{detail}; {effective.source}",excerpt=p.text[:120])
                else:
                    effective=first_line_indent(p,doc)
                    wanted=f'{rule["mm"]:g} мм'
                    if effective.number is None:
                        actual="Отступ задан в символах" if effective.mode=="characters" else "Не удалось определить отступ"
                        add(rule,place,wanted,f"{actual}; {effective.source}",kind="manual_review",excerpt=p.text[:120])
                    elif abs(effective.number-rule["mm"])>0.20:
                        add(rule,place,wanted,f"{effective.number:.2f} мм; {effective.source}",excerpt=p.text[:120])
        elif kind == "list_numbering":
            applicable = False
            for i, p in enumerate(paragraphs, 1):
                n=list_numbering(p,doc)
                if n.enabled:
                    applicable=True
                    if n.problem:
                        inspection_only=("ручная" in n.problem or "нескольким уровням" in n.problem)
                        add(rule,f"Список, абзац {i}","Определены ID списка и его уровень",n.problem,
                            kind="manual_review" if inspection_only else "violation",excerpt=p.text[:120])
        elif kind == "lexical_evidence":
            index = next((j for j,h in enumerate(headings) if norm_heading(h[2]) == "испытания"),None)
            applicable = index is not None
            if applicable:
                i, level, _ = headings[index]
                stop = next((h[0] for h in headings[index+1:] if h[1] <= level),len(paragraphs)+1)
                excerpt = " ".join(p.text for p in paragraphs[i:stop-1]).strip()
                markers = find_evidence(excerpt)
                if len(markers) < 2:
                    add(rule,f"Раздел «Испытания», абзац {i}",
                        "Упоминания методики и результатов; смысл проверяет человек",
                        ", ".join(markers) or "Лексические маркеры не найдены",
                        kind="manual_review",excerpt=excerpt[:240] or None)
        count = len(diagnostics)-before
        status = "skipped" if not applicable else (
            "review" if count and kind=="lexical_evidence" else "issues" if count else
            "evidence" if kind=="lexical_evidence" else "passed"
        )
        checks.append({"rule_id":rule["id"],"clause":rule["clause"],"title":rule["title"],
                       "category":rule["category"],"status":status,"findings":count})
    by_rule = {c["rule_id"]: c for c in checks}
    for conflict in resolution["conflicts"]:
        by_rule[conflict["rule_id"]] = {
            "rule_id": conflict["rule_id"], "clause": conflict["clause"], "title": conflict["title"],
            "category": conflict["category"], "status": "blocked", "findings": 0,
        }
    checks = [by_rule[e["rule_id"]] for e in resolution["entries"]]
    summary = {
        "blocked":len(resolution["conflicts"]),
        "rules":len(checks),"passed":sum(c["status"]=="passed" for c in checks),
        "skipped":sum(c["status"]=="skipped" for c in checks),
        "evidence":sum(c["status"]=="evidence" for c in checks),
        "issues":len(diagnostics),"errors":sum(d["severity"]=="error" for d in diagnostics),
        "warnings":sum(d["severity"]=="warning" for d in diagnostics),
        "fixable":sum(d["fixable"] for d in diagnostics),
    }
    return {
        "filename":filename,"profile":{"id":resolution.get("profile_id", PROFILE["id"]),"version":resolution.get("profile_version","1.1"),"title":resolution["title"],"description":resolution["description"]},
        "resolution":public_resolution(resolution),
        "summary":summary,"checks":checks,"diagnostics":diagnostics,
        "document":{"sections":len(sections),"paragraphs":len(paragraphs),"tables":len(doc.tables),
                    "figures":len(doc.inline_shapes),
                    "headings":[{"paragraph":i,"level":level,"title":title} for i,level,title in headings]},
        "elapsed_ms":round((time.perf_counter()-started)*1000,1),
    }


def analyze(raw, filename="document.docx", scenario="base", resolution=None):
    result = inspect_document(load_document(raw),filename,resolve(scenario) if resolution is None else resolution)
    result["sha256"] = hashlib.sha256(raw).hexdigest()
    return result


def apply_fixes(raw, filename="document.docx", scenario="base", resolution=None):
    resolution = resolution if resolution is not None else resolve(scenario)
    doc = load_document(raw)
    before = inspect_document(doc, filename, resolution)
    changes = []
    approved_fields = {}
    for rule in resolution["rules"]:
        if rule["kind"] != "margin" or not rule["fixable"] or rule["field"] not in AUTO_FIELDS:
            continue
        for i, section in enumerate(doc.sections,1):
            actual = mm(getattr(section,rule["field"]))
            if not expected_mm(actual,rule["mm"]):
                setattr(section,rule["field"],Mm(rule["mm"]))
                approved_fields[i,rule["field"]]=Mm(rule["mm"]).twips
                changes.append({"rule_id":rule["id"],"location":f"Секция {i}",
                                "before_mm":actual,"after_mm":rule["mm"]})
    fixed = raw
    if changes:
        output = io.BytesIO()
        doc.save(output)
        fixed = output.getvalue()
        compare_packages(raw,fixed,approved_fields)
    corrected_name = f"{filename.rsplit('.',1)[0]}-checked.docx"
    after = inspect_document(load_document(fixed),corrected_name,resolution)
    after["sha256"] = hashlib.sha256(fixed).hexdigest()
    findings_not_worse(before,after)
    return fixed, {"before":before["summary"],"after":after,"changes":changes,
                   "original_sha256":hashlib.sha256(raw).hexdigest()}
