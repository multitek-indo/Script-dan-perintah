#!/usr/bin/env python3
"""Browser tests against full-page HTTP fixture, same CSP script hash, embedded fixture images."""
import json,sys,shutil,base64,html as htmlmod
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
root=Path(sys.argv[1]);html=(root/'public.html').read_text();csp=(root/'public-csp.txt').read_text();assets=json.loads((root/'assets.json').read_text());n=0
from urllib.parse import urlsplit

def check(name,ok):
    global n
    assert ok,name;n+=1;print('[PASS]',name,flush=True)

# Browser navigation is blocked by this sandbox. Reuse actual Nginx response HTML
# and original script hash; allow data: only for fixture image bytes (not script).
for path,(f,typ) in assets.items():
    data='data:'+typ+';base64,'+base64.b64encode((root/f).read_bytes()).decode()
    html=html.replace('src="'+path+'"','src="'+data+'"').replace('href="'+path+'"','href="'+data+'"')
html=html.replace('<head>','<head><meta http-equiv="Content-Security-Policy" content="'+htmlmod.escape(csp.replace("img-src 'self'","img-src 'self' data:"),quote=True)+'">',1)
def active(p):return p.locator('.builder-slide:not([hidden])')
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
    for mobile in (False,True):
        label='HP' if mobile else 'Desktop'
        context=browser.new_context(viewport={'width':390 if mobile else 1440,'height':844 if mobile else 900},has_touch=mobile,is_mobile=mobile)
        context.route('**/*',lambda r:r.abort());p=context.new_page();p.set_content(html,wait_until='load')
        check(label+' CSP initialized, one banner visible',active(p).count()==1)
        check(label+' no navigation buttons or horizontal overflow',p.locator('.builder-controls,.builder-dots').count()==0 and p.evaluate('document.documentElement.scrollWidth <= innerWidth') and p.locator('.builder-slides').evaluate('(e)=>e.scrollWidth<=e.clientWidth+1'))
        first=active(p).get_attribute('id');link=active(p).locator('a');link.scroll_into_view_if_needed()
        if not mobile:link.hover();link.focus()
        expect(active(p)).not_to_have_attribute('id',first,timeout=6500)
        check(label+' autoplay rotates'+(' while hovered and focused' if not mobile else ''),True)
        second=active(p).get_attribute('id');link=active(p).locator('a');src=link.get_attribute('href')
        if mobile:link.tap()
        else:link.click()
        expect(p.locator('dialog')).to_be_visible();check(label+' opens selected original media',p.locator('dialog img').get_attribute('src')==src)
        expect(p.locator('dialog img')).to_have_js_property('complete',True);check(label+' full image loaded and contained',p.locator('dialog img').evaluate('(el)=>el.naturalWidth>0&&el.getBoundingClientRect().width<=innerWidth&&el.getBoundingClientRect().height<=innerHeight'))
        p.wait_for_timeout(3500);check(label+' rotation paused while viewer open',active(p).get_attribute('id')==second)
        if mobile:p.locator('.builder-lightbox-close').tap()
        else:p.keyboard.press('Escape')
        expect(p.locator('dialog')).not_to_be_visible();expect(active(p)).to_have_attribute('id',first,timeout=6500)
        check(label+' close resumes and loops',True);context.close()
    for mode in ('reduced','off','single'):
        content=html
        if mode=='off':content=content.replace('data-autoplay="1"','data-autoplay="0"')
        if mode=='single':
            import re
            content=re.sub(r'<article class="builder-slide" id="slide-2">.*?</article>','',content,count=1,flags=re.S)
        context=browser.new_context(reduced_motion='reduce' if mode=='reduced' else 'no-preference')
        context.route('**/*',lambda r:r.abort());p=context.new_page();p.set_content(content,wait_until='load')
        check(mode+' all available posters accessible without controls',active(p).count()==(1 if mode=='single' else 2))
        p.locator('.builder-slide a').first.click();check(mode+' opens viewer',p.locator('dialog').is_visible());p.locator('.builder-lightbox-close').click();context.close()
    browser.close()
print(f'TOTAL {n} Chromium full-page fixture assertions passed')
