"""Editable PowerPoint deck. Run with python-pptx installed."""
from pathlib import Path
import json
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches, Pt

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"docs"
prs=Presentation()
prs.slide_width=Inches(13.333)
prs.slide_height=Inches(7.5)
dark="17342A"; mint="C9F39D"; ink="172821"; paper="F4F3EA"; cream="FFFEF8"; sub="566B60"; line="D9E1D2"
def rgb(s): return RGBColor.from_string(s)
def rect(slide,x,y,w,h,fill,stroke=None,r=0):
    sh=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if r else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb=rgb(fill)
    if stroke: sh.line.color.rgb=rgb(stroke)
    else: sh.line.fill.background()
    if r: sh.adjustments[0]=r
    return sh
def label(slide,x,y,w,h,value,size=18,color=ink,bold=False,font="Arial"):
    tf=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)).text_frame
    tf.clear(); tf.word_wrap=True
    tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
    for i,part in enumerate(value.split("\n")):
        p=tf.paragraphs[0] if not i else tf.add_paragraph()
        p.space_after=Pt(3)
        p.line_spacing=1.10
        run=p.add_run(); run.text=part
        run.font.name=font; run.font.size=Pt(size); run.font.bold=bold; run.font.color.rgb=rgb(color)
    return tf
def slide(n,tag,night=False):
    s=prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid();s.background.fill.fore_color.rgb=rgb(dark if night else paper)
    c=mint if night else sub
    label(s,.63,.39,11,.3,f"NORMCONTROL  /  {tag}",12,c,True)
    rect(s,.63,7.00,12.05,.013,"426155" if night else line)
    label(s,.63,7.12,10,.2,"ВШПИ МФТИ  /  ПРОЕКТНЫЙ ПРАКТИКУМ",9,c,True)
    label(s,12.17,7.10,.5,.25,f"{n:02}",10,c,True)
    return s
def title(s,txt,desc=None):
    label(s,.63,.89,12,1.05,txt,40,ink,True)
    if desc: label(s,.65,1.82,12,.54,desc,17,sub)
def card(s,x,y,w,h,tag,head,body):
    rect(s,x,y,w,h,cream,line,r=.08)
    label(s,x+.21,y+.20,w-.42,.32,tag,11,sub,True)
    label(s,x+.21,y+.64,w-.42,.75,head,23,ink,True)
    label(s,x+.21,y+1.49,w-.42,h-1.6,body,16,sub)
def line_item(s,y,n,head,body):
    rect(s,.65,y,.50,.40,mint,r=.16)
    label(s,.73,y+.071,.34,.25,n,12,dark,True)
    label(s,1.34,y,4.0,.48,head,20,ink,True)
    label(s,5.25,y+.02,7.18,.62,body,16,sub)
    rect(s,.65,y+.74,12,.012,line)

s=slide(1,"ЗАЩИТА ПРОТОТИПА",True)
label(s,.65,1.48,10,1.45,"NormControl",73,"FFFEF1",True)
label(s,.72,3.04,7.25,1.45,"Локальная проверка\nтехнических документов DOCX",29,"E5EEDF",True)
label(s,.73,5.20,7.7,.7,"Демонстрационное ТЗ · отдельная копия · отчёт до и после",17,mint)
for x,y,t in [(9.35,1.75,"01   РАЗОБРАТЬ"),(9.35,2.77,"02   ПРОВЕРИТЬ"),(9.35,3.79,"03   ИСПРАВИТЬ"),(9.35,4.81,"04   ПРОГНАТЬ СНОВА")]:
    rect(s,x,y,3.1,.69,"28463A","47685A",r=.11)
    label(s,x+.18,y+.19,2.8,.34,t,13,mint,True)

s=slide(2,"КОНЦЕПЦИЯ")
title(s,"Что получает инженер","Из замечания должно быть понятно, где ошибка и что делать дальше.")
card(s,.65,2.55,3.9,3.35,"01 / МЕСТО","Секция или абзац","Ссылка на элемент структуры, а не абстрактное «неверно оформлено».")
card(s,4.72,2.55,3.9,3.35,"02 / ПРАВИЛО","Ожидалось / найдено","Значение, пункт проверочного профиля и возможность исправления.")
card(s,8.79,2.55,3.9,3.35,"03 / ДЕЙСТВИЕ","Отдельная копия","Исправляем поля, повторяем проверку и показываем, что осталось.")

s=slide(3,"АРХИТЕКТУРА")
title(s,"От файла до отчёта","Resolver объединяет требования; Safety Gate проверяет допустимость правок.")
for x, n, head, body in [(0.65,"01","React + TS","Загрузка,\nфильтры, сравнение"),(3.64,"02","FastAPI","Обработка файла,\nконтракт ответа"),(6.63,"03","DOCX","Секции, абзацы,\nрисунки и стили"),(9.62,"04","Профиль","7 правил,\nссылки на пункты")]:
    card(s,x,2.55,2.82,2.95,n,head,body)
label(s,.65,6.03,12,.45,"Повторный прогон: новый DOCX → те же детерминированные правила → сравнение.",17,sub)

s=slide(4,"ДЕМОНСТРАЦИЯ")
title(s,"Семь замечаний. Два исправления.")
if (OUT/"03-comparison.png").exists():
    from PIL import Image
    image_path=OUT/"03-comparison.png"
    img=Image.open(image_path)
    crop=img.crop((0,0,img.width,min(img.height,475)))
    crop_path=OUT/"slide-demo.png"; crop.save(crop_path)
    s.shapes.add_picture(str(crop_path),Inches(.65),Inches(2.05),width=Inches(7.75))
else:
    rect(s,.65,2.05,7.75,3.60,cream,line,r=.08)
    label(s,.94,2.47,6.8,.65,"7 → 5 замечаний",34,ink,True)
    label(s,.94,3.60,6.8,1.4,"NC-02  Левое поле · секция 1\n22 мм → 30 мм",18,sub)
card(s,8.64,2.05,4.03,3.60,"ПОКАЗАТЬ ВЖИВУЮ","1 → 2 → 3","Открыть пример.\nРаскрыть левое поле.\nИсправить и скачать копию.")
label(s,.65,6.48,12,.32,"После исправления полей остаются 5 замечаний, которые должен разобрать человек.",15,sub)

s=slide(5,"ВЕРИФИКАЦИЯ")
title(s,"Что было проверено","Воспроизводимые результаты на собственных синтетических DOCX.")
line_item(s,2.39,"01","Автоматические тесты","45 тестов: правила, импорт JSON, наследование стилей, нумерация, LLM и SQLite.")
line_item(s,3.27,"02","Повторный запуск","После первого исправления полей второй запуск не делает новых правок.")
line_item(s,4.15,"03","Чистый пример","Формальных замечаний нет; содержательные маркеры не приравнены к приёмке.")
line_item(s,5.03,"04","Воспроизводимость","Два входных DOCX, открытые ожидаемые результаты и скрипт повторного прогона.")

s=slide(6,"REQUIREMENT RESOLVER")
title(s,"30 мм или 25 мм? Не угадываем.")
if (OUT/"04-conflict.png").exists():
    from PIL import Image
    image_path=OUT/"04-conflict.png"
    img=Image.open(image_path)
    crop=img.crop((0,0,img.width,min(img.height,475)))
    crop_path=OUT/"slide-conflict.png"; crop.save(crop_path)
    s.shapes.add_picture(str(crop_path),Inches(.65),Inches(2.05),width=Inches(7.75))
else:
    rect(s,.65,2.05,7.75,3.60,cream,line,r=.08)
    label(s,.94,2.47,6.8,.65,"30 мм  ≠  25 мм",34,ink,True)
    label(s,.94,3.6,6.6,1.3,"Два источника. Левое поле заблокировано. Правое поле исправлено.",18,sub)
card(s,8.64,2.05,4.03,3.60,"ПОСЛЕ ПОВТОРНОГО ПРОГОНА","Конфликт сохранён","Правое поле: 19 → 15 мм. Левое осталось 22 мм до согласования.")
label(s,.65,6.48,12,.32,"Совпадающие требования объединяются; обе ссылки сохраняются.",15,sub)

s=slide(7,"ЛОКАЛЬНАЯ LLM")
title(s,"Что подтверждает текст?","Четыре демонстрационных правила. Ни одно не меняет документ.")
card(s,.65,2.52,3.90,3.50,"01 / ВХОД","Фрагмент DOCX","Методика, условия, измерения и вывод. Для каждого правила берём абзацы нужного раздела.")
card(s,4.72,2.52,3.90,3.50,"02 / МОДЕЛЬ","Локальный вывод","Модель указывает абзац. Сервер берёт цитату из DOCX, а не из ответа модели.")
card(s,8.79,2.52,3.90,3.50,"03 / ЧЕЛОВЕК","Проверка результата","У модели бывают ошибки. Цитату можно сверить, а автоправку в этой ветке не предлагаем.")
label(s,.65,6.45,12,.32,"Демо: открой «Семантика», затем «Пример с доказательствами».",15,sub)

s=slide(8,"ЭКСПЕРИМЕНТ")
title(s,"Как проверили модель","Один набор: восемь синтетических примеров, четыре правила.")
comparisons=[]
for n in ("qwen25","qwen3"):
    f=OUT/f"semantic-benchmark-{n}.json"
    if f.exists():
        data=json.loads(f.read_text()); m=data["metrics"]
        comparisons.append((("Qwen3 4B" if n=="qwen3" else "Qwen2.5 1.5B"),f'F1 {m["f1"]:.2f} · {m["fp"]} FP · {m["median_ms"]/1000:.1f} с медиана'.replace(".",",")))
for i,(model,metrics) in enumerate(comparisons):
    line_item(s,2.55+i*1.04,f"{i+1:02}",model,metrics)
line_item(s,4.75,"03","Ограничение","Это пробный прогон, не метрика приёмки. Нужен размеченный корпус заказчика.")
label(s,.65,6.45,12,.32,"Время включает загрузку модели. Результаты, входы и скрипт приложены к проекту.",15,sub)

s=slide(9,"ПОЛЬЗОВАТЕЛЬСКИЕ ПРАВИЛА")
title(s,"Один DOCX, два профиля","Правила можно загрузить из JSON. Пересобирать приложение не надо.")
card(s,.65,2.52,5.92,3.55,"ПРОФИЛЬ A / ПОЛЯ","2 → 0 замечаний","Оба поля можно поправить автоматически. Программа сохраняет отдельный DOCX.")
card(s,6.76,2.52,5.92,3.55,"ПРОФИЛЬ B / ТАБЛИЦА","2 ручных замечания","Проверяются столбцы и повторяемая шапка. Содержимое таблицы не меняется.")
label(s,.65,6.45,12,.32,"Перед запуском проверяем структуру JSON. Перед правкой сверяем версию профиля.",15,sub)

s=slide(10,"РАЗБОР WORD")
title(s,"Абзац наследует оформление","Сравниваем фактический интервал и отступ, а не только параметры самого абзаца.")
card(s,.65,2.52,5.92,3.55,"НАСЛЕДОВАНИЕ","1,5 строки и 12,5 мм","По цепочке стилей получены правильные значения. Замечаний по абзацу нет.")
card(s,6.76,2.52,5.92,3.55,"ПЕРЕОПРЕДЕЛЕНИЕ","1 строка и 0 мм","Автор задал параметры напрямую. Программа показывает разницу и её источник.")
label(s,.65,6.45,12,.32,"Дополнительно: сломанная ссылка списка на определение нумерации.",15,sub)

s=slide(11,"OCR / VLM")
title(s,"Как читается идентификатор на скане","Четыре синтетических изображения; точное совпадение поля Test ID.")
card(s,.65,2.52,5.92,3.55,"ТЕКСТОВОЕ РАСПОЗНАВАНИЕ","Tesseract · 4 из 4","Медиана 0,15 с. Для предсказуемого текстового поля быстрый и точный результат на этом наборе.")
card(s,6.76,2.52,5.92,3.55,"МОДЕЛЬ ПО ИЗОБРАЖЕНИЮ","SmolVLM · 3 из 4","Медиана 13,41 с без загрузки. На мелком размытом тексте RX-2097 прочитала как RX-2007.")
label(s,.65,6.45,12,.32,"Локальный прогон на CPU. Малый синтетический набор; не результат приёмки.",15,sub)

s=slide(12,"ГРАНИЦЫ И СЛЕДУЮЩИЙ ШАГ")
title(s,"Что можно принять сейчас")
card(s,.65,2.24,5.92,3.83,"ГОТОВО","Демонстрационный контур","Веб-интерфейс, правила и безопасные правки. Локальная LLM по четырём демо-правилам, SQLite-журнал без хранения текста.")
card(s,6.76,2.24,5.92,3.83,"НУЖНО ДЛЯ ПРИЁМКИ","Данные проекта","Подключить исходный реестр и согласованный корпус. Проверить реальные правила и отдельно оценить локальную модель по Human Review.")
label(s,.65,6.48,12,.35,"95% и F1 ≥ 0,80 на корпусе заказчика не подтверждены. OCR/VLM пока отдельный эксперимент.",15,sub)

prs.core_properties.title="NormControl · Защита прототипа"
prs.core_properties.subject="Проектный практикум · ВШПИ МФТИ"
prs.save(OUT/"NormControl-Защита-0.5.pptx")
