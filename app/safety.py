"""Проверки кандидата перед выдачей копии. При сомнении копия отклоняется."""
from collections import Counter
import io
from zipfile import ZipFile

from lxml import etree

PART="word/document.xml"
W="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
AUTO_FIELDS={"left_margin":"left","right_margin":"right","top_margin":"top"}


class UnsafeCorrection(ValueError):
    """Исправленный документ не прошёл проверки сохранности."""


def compare_packages(original: bytes, candidate: bytes, approved: dict[tuple[int,str],int]):
    with ZipFile(io.BytesIO(original)) as a, ZipFile(io.BytesIO(candidate)) as b:
        a_names={info.filename for info in a.infolist() if not info.is_dir()}
        b_names={info.filename for info in b.infolist() if not info.is_dir()}
        if a_names!=b_names or any(a.read(name)!=b.read(name) for name in a_names-{PART}):
            raise UnsafeCorrection("Внутренние компоненты DOCX изменились вне основного документа. Копия не выдана.")
        if any(field not in AUTO_FIELDS or section<1 for section,field in approved):
            raise UnsafeCorrection("Попытка правки вне разрешённого списка. Копия не выдана.")
        def without_approved_margins(data, candidate_side=False):
            xml=etree.fromstring(data,parser=etree.XMLParser(resolve_entities=False,no_network=True))
            sections=xml.xpath(
                "./w:body//w:p/w:pPr/w:sectPr | ./w:body/w:sectPr",
                namespaces={"w":W[1:-1]},
            )
            for (index,field), twips in approved.items():
                if index>len(sections):
                    raise UnsafeCorrection("Не удалось однозначно определить секцию правки. Копия не выдана.")
                node=sections[index-1].find(W+"pgMar")
                attr=W+AUTO_FIELDS[field]
                if candidate_side and (node is None or node.get(attr)!=str(twips)):
                    raise UnsafeCorrection("В итоговом DOCX не найдено ожидаемое значение поля. Копия не выдана.")
                if node is not None:
                    node.attrib.pop(attr,None)
                    if len(node)==0 and not node.attrib and not (node.text or "").strip():
                        if node.tail and node.tail.strip():
                            continue
                        node.getparent().remove(node)
            return etree.tostring(xml,method="c14n")
        if without_approved_margins(a.read(PART))!=without_approved_margins(b.read(PART),True):
            raise UnsafeCorrection("Обнаружены изменения за пределами согласованных полей и секций. Копия не выдана.")


def findings_not_worse(before, after):
    def as_counts(report):
        return Counter(
            (d["rule_id"],d["location"],d["expected"],d["actual"],d["kind"])
            for d in report["diagnostics"]
        )
    if as_counts(after)-as_counts(before):
        raise UnsafeCorrection("Повторная проверка нашла новое замечание. Копия не выдана.")
