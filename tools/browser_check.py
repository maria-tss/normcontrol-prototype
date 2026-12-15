"""Сквозной прогон локального интерфейса в Chromium. Требуется Playwright."""
from __future__ import annotations

import os
from pathlib import Path

from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs'
BASE=os.environ.get('NORMCONTROL_URL','http://127.0.0.1:8000')
CHROME=os.environ.get('CHROMIUM_PATH','/usr/bin/chromium')

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=CHROME if Path(CHROME).exists() else None,
                               headless=True,args=['--no-sandbox'])
    p=browser.new_page(viewport={'width':1366,'height':1000},accept_downloads=True)
    faults=[]
    p.on('pageerror',lambda error:faults.append(str(error)))
    p.goto(BASE,wait_until='networkidle')
    expect(p.get_by_role('heading',name='Проверить документ')).to_be_visible()
    p.screenshot(path=OUT/'01-overview.png',full_page=True)
    p.get_by_role('button',name='Пример с ошибками').click()
    expect(p.locator('.finding')).to_have_count(7)
    p.get_by_role('button',name='Автоисправимые').click()
    expect(p.locator('.finding')).to_have_count(2)
    p.get_by_role('button',name='Все',exact=True).click()
    p.locator('.finding summary').nth(1).click()
    expect(p.get_by_text('22 мм',exact=True)).to_be_visible()
    p.screenshot(path=OUT/'02-findings.png',full_page=True)
    p.get_by_role('button',name='Исправить поля').click()
    expect(p.get_by_text('Изменено полей: 2. Замечаний: 7 → 5.')).to_be_visible()
    expect(p.locator('.finding')).to_have_count(5)
    p.get_by_role('button',name='До',exact=True).click()
    expect(p.locator('.finding')).to_have_count(7)
    p.get_by_role('button',name='После',exact=True).click()
    expect(p.locator('.finding')).to_have_count(5)
    with p.expect_download() as downloaded:
        p.get_by_role('button',name='Исправленный DOCX').click()
    f=downloaded.value
    assert f.suggested_filename.endswith('-checked.docx')
    with p.expect_download() as json_download:
        p.get_by_role('button',name='JSON',exact=True).click()
    assert json_download.value.suggested_filename=='normcontrol-report.json'
    p.locator('#result').screenshot(path=OUT/'03-comparison.png')
    p.locator('input[type=file]').set_input_files(str(ROOT/'samples'/'clean.docx'))
    expect(p.get_by_text('В рамках этого профиля замечаний нет.')).to_be_visible()
    p.get_by_role('button',name='Чистый пример').click()
    expect(p.get_by_text('В рамках этого профиля замечаний нет.')).to_be_visible()
    p.get_by_role('button',name='Пример с ошибками').click()
    expect(p.locator('.finding')).to_have_count(7)
    p.get_by_label('Набор требований').select_option('conflict')
    expect(p.get_by_role('heading',name='Конфликт требований')).to_be_visible()
    expect(p.locator('.conflict-sources').get_by_text('30 мм',exact=True)).to_be_visible()
    expect(p.locator('.conflict-sources').get_by_text('25 мм',exact=True)).to_be_visible()
    expect(p.locator('.finding')).to_have_count(6)
    p.get_by_role('button',name='Автоисправимые').click()
    expect(p.locator('.finding')).to_have_count(1)
    expect(p.locator('.finding').get_by_text('Правое поле',exact=True)).to_be_visible()
    p.get_by_role('button',name='Исправить поля').click()
    expect(p.get_by_text('Изменено полей: 1. Замечаний: 6 → 5.')).to_be_visible()
    expect(p.get_by_text('Автоисправление заблокировано')).to_be_visible()
    expect(p.locator('.finding')).to_have_count(5)
    p.locator('#result').screenshot(path=OUT/'04-conflict.png')
    p.get_by_label('Набор требований').select_option('aligned')
    expect(p.locator('.finding')).to_have_count(9)
    expect(p.locator('.rules-meta').get_by_text('Объединено:')).to_contain_text('1')
    link=p.locator('.profile-rule').filter(has_text='Левое поле')
    link.locator('summary').click()
    expect(link.get_by_text('Демонстрационное ТЗ · согласованное',exact=False)).to_be_visible()
    p.locator('#profile').screenshot(path=OUT/'05-merged.png')
    mobile=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    mobile.goto(BASE,wait_until='networkidle')
    expect(mobile.get_by_role('heading',name='Проверить документ')).to_be_visible()
    mobile.get_by_role('button',name='Пример с ошибками').click()
    expect(mobile.locator('.finding')).to_have_count(7)
    assert mobile.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
    assert not faults, faults
    browser.close()
    print('Chromium: выбор демо, 7 замечаний, фильтр, раскрытие, повторная проверка 7→5, оба скачивания, загрузка файла, конфликт 30/25, независимое исправление, объединение источников и мобильная вёрстка — OK')
