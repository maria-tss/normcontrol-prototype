"""Два воспроизводимых синтетических DOCX для демо; чужих данных нет."""
from __future__ import annotations

import io
import struct
import zlib
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.shared import Mm

ROOT = Path(__file__).resolve().parents[1]


def sample_figure():
    width,height=180,80
    def chunk(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))
    def color(x,y):
        if 21<=x<160 and (y in (62,63) or x in (21,22) and 14<=y<=62):
            return bytes((105,118,146))
        for start,top in ((37,43),(69,29),(101,34),(133,18)):
            if start<=x<start+16 and top<=y<62:
                return bytes((49,92,206))
        return bytes((236,242,252))
    rows=b"".join(b"\0"+b"".join(color(x,y) for x in range(width)) for y in range(height))
    return io.BytesIO(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",width,height,8,2,0,0,0))+
                      chunk(b"IDAT",zlib.compress(rows))+chunk(b"IEND",b""))


def margins(section,left=30,right=15,width=210,height=297):
    section.page_width=Mm(width); section.page_height=Mm(height)
    section.left_margin=Mm(left); section.right_margin=Mm(right)


def make(case):
    broken = case=="with-issues"
    doc=Document()
    margins(doc.sections[0],22 if broken else 30,15)
    doc.core_properties.title="Стенд мониторинга температуры"
    doc.core_properties.subject="Демонстрационный документ NormControl"
    doc.add_heading("Стенд мониторинга температуры",0)
    doc.add_paragraph("Синтетический технический отчёт для демонстрации NormControl.")
    doc.add_heading("Назначение",1)
    doc.add_paragraph("Стенд измеряет температуру и сохраняет результаты в журнале.")
    doc.add_heading("Конфигурация",1)
    t=doc.add_table(rows=2,cols=2)
    t.cell(0,0).text,t.cell(0,1).text="Параметр","Значение"
    t.cell(1,0).text,t.cell(1,1).text="Интервал измерений","5 секунд"
    doc.add_picture(sample_figure(),width=Mm(80))
    doc.add_paragraph("График к стенду" if broken else "Рисунок 1 — Наблюдения на стенде")
    doc.add_heading("Испытания",1)
    doc.add_paragraph("Стенд включили. Документ дополняется." if broken else
                      "Методика: сравнить показания при трёх температурах. Результаты измерений внесены в журнал.")
    sec=doc.add_section(WD_SECTION.NEW_PAGE)
    margins(sec,30,19 if broken else 15,216 if broken else 210,279 if broken else 297)
    doc.add_heading("Конфигурация" if broken else "Заключение",1)
    doc.add_paragraph("В разделе приведено описание следующей итерации.")
    (ROOT/"samples").mkdir(exist_ok=True)
    doc.save(ROOT/"samples"/f"{case}.docx")


if __name__=="__main__":
    for case in ("with-issues","clean"):
        make(case)
