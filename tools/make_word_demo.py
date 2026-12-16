from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm


def sample():
    doc=Document()
    base=doc.styles.add_style("Базовый стиль отчёта", WD_STYLE_TYPE.PARAGRAPH)
    base.paragraph_format.line_spacing=1.5
    base.paragraph_format.first_line_indent=Mm(12.5)
    body=doc.styles.add_style("Текст отчёта", WD_STYLE_TYPE.PARAGRAPH)
    body.base_style=base
    doc.add_heading("Испытания", level=1)
    doc.add_paragraph("Первый абзац наследует интервал и отступ от базового стиля.", style=body)
    p=doc.add_paragraph("Во втором абзаце интервал и отступ переопределены вручную.", style=body)
    p.paragraph_format.line_spacing=1.0
    p.paragraph_format.first_line_indent=Mm(0)
    doc.add_paragraph("Для этого абзаца ошибочно выбран обычный стиль.")
    doc.add_paragraph("Штатный нумерованный элемент.", style="List Number")
    p=doc.add_paragraph("У этого пункта отсутствует определение списка.")
    num=p._p.get_or_add_pPr().get_or_add_numPr()
    num.get_or_add_numId().val=999
    doc.add_heading("Заключение", level=1)
    doc.add_paragraph("Демо использует синтетический текст.",style=body)
    return doc


if __name__=="__main__":
    sample().save(Path(__file__).resolve().parents[1]/"samples/word-structure.docx")
