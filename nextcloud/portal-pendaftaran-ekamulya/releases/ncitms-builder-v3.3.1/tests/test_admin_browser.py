#!/usr/bin/env python3
"""Inspect generated admin HTML from integration run, no production DB or network."""
import sys,shutil,re
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]);n=0
def check(name,condition):
    global n
    assert condition,name
    n+=1;print('[PASS]',name,flush=True)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
    context=browser.new_context(viewport={'width':390,'height':844});context.route('**/*',lambda route:route.abort())
    page=context.new_page()
    def show(sec):page.set_content((root/(sec+'.html')).read_text(),wait_until='domcontentloaded')
    for sec in ('profile','hero','style','forms','announcements','guide','nav','media','seo','analytics','backup','maintenance'):
        show(sec)
        check('Mobile layout '+sec,page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
    show('hero');check('Hero selected media by readable name',page.locator('select[name=banners_0_image] option:checked').inner_text()!='Tidak digunakan')
    page.locator('details.builder-editor-row summary').first.click();check('Expand new banner slot',page.locator('select[name=banners_2_image]').is_visible())
    page.locator('select[name=banners_0_order]').select_option('2');page.locator('select[name=banners_1_order]').select_option('1')
    check('Native browser FormData includes reorder and collapsed slots',page.locator('form').filter(has=page.locator('input[name=action][value=hero]')).evaluate('(el)=>{const d=new FormData(el);return d.get("banners_0_order")==="2"&&d.get("banners_1_order")==="1"&&d.has("banners_7_image")}'))
    show('style');check('Native color input and labels',page.locator('input[type=color]').count()==2 and page.locator('select[name=font] option:checked').inner_text()=='Georgia — klasik')
    show('announcements');check('Native date and popup fields',page.locator('input[name=announcements_0_start]').get_attribute('type')=='datetime-local' and page.locator('select[name=announcements_0_popup] option:checked').inner_text()=='Pengumuman dan popup')
    show('guide');page.locator('textarea[name=faq_0_a]').fill('Kalimat pertama\nKalimat kedua');check('FAQ answer accepts multiple lines',page.locator('textarea[name=faq_0_a]').input_value()=='Kalimat pertama\nKalimat kedua')
    show('nav');check('External menu destination readable',page.locator('select[name=nav_1_dest] option:checked').inner_text()=='Website lain (HTTPS)')
    page.set_viewport_size({'width':1366,'height':900});show('hero');check('Desktop hero layout',page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
    browser.close()
print(f'TOTAL {n} Chromium admin DOM assertions passed')
