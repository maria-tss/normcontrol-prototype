"""Read-only WordprocessingML inspection, intentionally not a layout engine."""
from __future__ import annotations

from dataclasses import dataclass

from docx.oxml.ns import qn

W = "w:"


def attr(node, name):
    return node.get(qn(W+name)) if node is not None else None


def child(node, name):
    return node.find(qn(W+name)) if node is not None else None


def integer(raw):
    try:
        return int(raw) if raw is not None else None
    except (ValueError, TypeError):
        return None


def layers(paragraph, doc):
    ppr = paragraph._p.pPr
    if ppr is not None:
        yield ppr, "напрямую"
    style, seen = paragraph.style, set()
    while style is not None and style.style_id not in seen:
        seen.add(style.style_id)
        ppr = child(style.element, "pPr")
        if ppr is not None:
            yield ppr, f"стиль «{style.name}»"
        style = style.base_style
    ppr = child(child(child(doc.styles.element, "docDefaults"), "pPrDefault"),"pPr")
    if ppr is not None:
        yield ppr, "настройки документа"


@dataclass(frozen=True)
class Value:
    number: float | None
    mode: str
    source: str


def line_spacing(paragraph, doc):
    for ppr, source in layers(paragraph, doc):
        spacing = child(ppr, "spacing")
        line = attr(spacing,"line")
        if line is None:
            continue
        n = integer(line)
        if n is None or n < 0:
            return Value(None, "unknown", source)
        mode = attr(spacing,"lineRule") or "auto"
        if mode=="auto":
            return Value(n/240,"multiple",source)
        if mode in {"exact","atLeast"}:
            return Value(n/20,mode,source)
        return Value(None,"unknown",source)
    return Value(1.0,"multiple","значение по умолчанию")


def first_line_indent(paragraph, doc):
    for ppr, source in layers(paragraph, doc):
        ind = child(ppr,"ind")
        raw = {name:attr(ind,name) for name in ("hanging","firstLine","hangingChars","firstLineChars")}
        if not any(v is not None for v in raw.values()):
            continue
        # Word can use character-based units, which aren't reliably convertible to mm.
        if raw["hangingChars"] is not None or raw["firstLineChars"] is not None:
            return Value(None,"characters",source)
        side = "hanging" if raw["hanging"] is not None else "firstLine"
        n=integer(raw[side])
        return Value(((-1 if side=="hanging" else 1)*n*25.4/1440) if n is not None else None,
                     "mm" if n is not None else "unknown", source)
    return Value(0.0,"mm","значение по умолчанию")


@dataclass(frozen=True)
class Numbering:
    enabled: bool
    num_id: int | None
    level: int | None
    problem: str | None = None


def list_numbering(paragraph, doc):
    number = level = None
    level_in_style = False
    seen_numpr = False
    for ppr, source in layers(paragraph, doc):
        prop = child(ppr, "numPr")
        if prop is None:
            continue
        seen_numpr = True
        if number is None:
            number = attr(child(prop,"numId"),"val")
        if level is None:
            level = attr(child(prop,"ilvl"),"val")
            level_in_style = source.startswith("стиль")
    if not seen_numpr or number=="0":
        return Numbering(False,None,None)
    num = integer(number)
    lo = integer(level)
    if num is None or num < 1:
        return Numbering(True,num,lo,"В абзаце есть свойства списка, но нет действительного numId")
    if level is not None and (lo is None or not 0 <= lo <= 8):
        return Numbering(True,num,lo,"Уровень списка вне диапазона 0–8")
    try:
        root = doc.part.numbering_part.element
    except (KeyError, NotImplementedError):
        return Numbering(True,num,lo,"В DOCX нет части numbering.xml")
    links = [e for e in root.findall(qn("w:num")) if integer(attr(e,"numId"))==num]
    if len(links)!=1:
        return Numbering(True,num,lo,f"Ссылка numId={num} не указывает на единственное определение")
    linked=links[0]
    abs_id=integer(attr(child(linked,"abstractNumId"),"val"))
    if abs_id is None:
        return Numbering(True,num,lo,f"Для numId={num} не указан abstractNumId")
    matches=[e for e in root.findall(qn("w:abstractNum")) if integer(attr(e,"abstractNumId"))==abs_id]
    if len(matches)!=1:
        return Numbering(True,num,lo,f"Не найдено однозначное определение abstractNumId={abs_id}")
    definition=matches[0]
    if child(definition,"numStyleLink") is not None:
        return Numbering(True,num,lo,"Нумерация ссылается на отдельный стиль списка; нужна ручная проверка")
    formats={integer(attr(e,"ilvl")):e for e in definition.findall(qn("w:lvl"))}
    for ov in linked.findall(qn("w:lvlOverride")):
        lvl=child(ov,"lvl")
        if lvl is not None:
            formats[integer(attr(ov,"ilvl"))]=lvl
    if lo is None or level_in_style:
        associated=[i for i,lvl in formats.items() if attr(child(lvl,"pStyle"),"val")==paragraph.style.style_id]
        if len(associated)>1:
            return Numbering(True,num,None,"Стиль абзаца соответствует нескольким уровням списка")
        lo=associated[0] if associated else 0
    if lo not in formats or lo is None:
        return Numbering(True,num,lo,f"Уровень {lo} не определён для numId={num}")
    return Numbering(True,num,lo)


def ordinary_paragraphs(doc, heading_level, caption_pattern):
    for i, p in enumerate(doc.paragraphs, 1):
        if not p.text.strip() or heading_level(p) is not None or caption_pattern.match(p.text.strip()):
            continue
        if p._p.xpath(".//w:drawing") or any(child(el,"numPr") is not None for el,_ in layers(p,doc)):
            continue
        yield i,p
