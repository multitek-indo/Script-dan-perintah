"""Browser test on exact Nginx response with CSP as meta and simulated images."""
from pathlib import Path
import re,sys,html,shutil,json,base64,io
from PIL import Image
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]); page=(root/'public.html').read_text(); csp=(root/'public-csp.txt').read_text(); n=0
for i,(path,_) in enumerate(json.loads((root/'assets.json').read_text()).items()):
    b=io.BytesIO();Image.new('RGB',(360,480),['#254d87','#efbc62','#336f51'][i%3]).save(b,'PNG'); url='data:image/png;base64,'+base64.b64encode(b.getvalue()).decode();page=page.replace('src="'+path+'"','src="'+url+'"').replace('href="'+path+'"','href="'+url+'"')
page=page.replace('<head>','<head><meta http-equiv="Content-Security-Policy" content="'+html.escape(csp.replace("img-src 'self'","img-src 'self' data:"),quote=True)+'">',1)
def check(name,ok):
    global n
    assert ok,name;n+=1;print('[PASS]',name,flush=True)
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
    for w,h in ((1440,900),(390,844)):
        ctx=browser.new_context(viewport={'width':w,'height':h},has_touch=w<500,is_mobile=w<500);ctx.route('**/*',lambda route:route.abort());tab=ctx.new_page();tab.set_content(page,wait_until='load');label=str(w)+'px'
        check(label+' no visible login in header',tab.locator('header a[href="/admin/"]').count()==0 and tab.locator('footer .staff-access').count()==1)
        check(label+' announcement no overlap',tab.locator('.builder-popup-inline').evaluate('(el)=>getComputedStyle(el).position!=="fixed" && el.getBoundingClientRect().bottom<=document.querySelector(".hero").getBoundingClientRect().top'))
        check(label+' no horizontal overflow',tab.evaluate('document.documentElement.scrollWidth<=innerWidth'))
        check(label+' carousel initializes',tab.locator('.builder-carousel').get_attribute('data-ready')=='1')
        tab.locator('#slide-2:not([hidden])').wait_for(state="visible",timeout=5500);check(label+' carousel still rotates',True)
        q=tab.locator('input[name=q]');q.scroll_into_view_if_needed();q.fill('notfound');check(label+' live search empty',tab.locator('.builder-search-empty').is_visible() and tab.locator('#formulir .count').inner_text()=='0 formulir')
        before=tab.evaluate('scrollY');q.press('Enter');check(label+' no reload or scroll jump',q.input_value()=='notfound' and abs(tab.evaluate('scrollY')-before)<3)
        tab.locator('[data-reset]').click();check(label+' reset restores results',tab.locator('.form-card:visible').count()>0 and q.input_value()=='')
        q.fill('Form Tes');check(label+' matching search',tab.locator('.form-card:visible').count()>0 and not tab.locator('.builder-search-empty').is_visible())
        ctx.close()
    browser.close()
print(f'TOTAL {n} Chromium assertions passed')
