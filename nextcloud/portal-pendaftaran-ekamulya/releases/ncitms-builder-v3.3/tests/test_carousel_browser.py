#!/usr/bin/env python3
"""Chromium DOM fixture test; no network or production DB. Uses real renderer and JS."""
import base64,io,sys,shutil
from pathlib import Path
from copy import deepcopy
from PIL import Image
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import ncitms_builder as m
cfg=deepcopy(m.DEFAULT)
cfg['banners']=[{'image':'1'*24,'caption':'Satu'},{'image':'2'*24,'caption':'Dua'}]
cfg['slideshow_seconds']=3
buf=io.BytesIO();Image.new('RGB',(600,900),'blue').save(buf,'PNG');src='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
def fixture(c):
    content=m.render_slides(c)
    for row in c['banners']:content=content.replace(m.mediaurl(row['image']),src)
    return '<html><head><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; script-src \'sha256-'+m.SLIDES_HASH+'\'"><style>'+m.CSS+'</style></head><body style="background:#103d38">'+content+m.SLIDES_TAG+'</body></html>'
n=0
def check(name,condition):
    global n
    assert condition,name;n+=1;print('[PASS]',name,flush=True)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
    page=b.new_page(viewport={'width':500,'height':800});page.set_content(fixture(cfg));page.mouse.move(490,790)
    check('CSP-authorized script initialized',page.locator('.builder-controls').is_visible())
    expect(page.locator('[data-index="1"]')).to_have_attribute("aria-current","true",timeout=6000)
    page.wait_for_timeout(650)
    check('Autoplay physically scrolls to second slide',page.locator('.builder-slides').evaluate('(el)=>el.scrollLeft')>300)
    expect(page.locator('[data-index="0"]')).to_have_attribute("aria-current","true",timeout=6000)
    check('Autoplay loops',True)
    page.locator('[data-play]').click();page.mouse.move(490,790);page.locator('[data-play]').evaluate('(el)=>el.blur()');page.wait_for_timeout(3600)
    check('Pause stops rotation',page.locator('[data-index="0"]').get_attribute('aria-current')=='true' and page.locator('[data-play]').inner_text()=='Putar')
    page.locator('[data-next]').click();page.wait_for_timeout(650)
    check('Manual next works while paused',page.locator('[data-index="1"]').get_attribute('aria-current')=='true' and page.locator('.builder-slides').evaluate('(el)=>el.scrollLeft')>300)
    page.locator('[data-prev]').click();page.wait_for_timeout(650)
    check('Manual previous works',page.locator('[data-index="0"]').get_attribute('aria-current')=='true' and page.locator('.builder-slides').evaluate('(el)=>el.scrollLeft')<10)
    check('Portrait poster fit is contain',page.locator('.builder-slide img').first.evaluate('(img)=>img.complete && img.naturalHeight===900 && getComputedStyle(img).objectFit==="contain"'))
    check('Mobile fixture has no horizontal page overflow',page.evaluate('document.documentElement.scrollWidth <= innerWidth'))
    page.close()
    page=b.new_page(reduced_motion='reduce');page.set_content(fixture(cfg));page.wait_for_timeout(3500)
    check('Reduced motion disables initial autoplay',page.locator('[data-play]').inner_text()=='Putar' and page.locator('[data-index="0"]').get_attribute('aria-current')=='true')
    page.close();page=b.new_page();cfg['slideshow_auto']=False;page.set_content(fixture(cfg));page.wait_for_timeout(3500)
    check('Admin autoplay off respected',page.locator('[data-play]').inner_text()=='Putar' and page.locator('[data-index="0"]').get_attribute('aria-current')=='true')
    b.close()
print(f'TOTAL {n} Chromium fixture assertions passed')
