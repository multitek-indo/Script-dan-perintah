#!/usr/bin/env python3
"""Full Nginx response fixture with its exact script and CSP; only images become data URIs."""
import json,sys,shutil,base64,html as htmlmod,re,io
from PIL import Image,ImageDraw
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
mode=sys.argv[2] if len(sys.argv)>2 else 'all';root=Path(sys.argv[1]);content=(root/'public.html').read_text();csp=(root/'public-csp.txt').read_text();assets=json.loads((root/'assets.json').read_text());n=0
for i,(path,(f,typ)) in enumerate(assets.items()):
    # Small, distinct stand-in images prevent huge data URLs in browser fixtures.
    img=Image.new('RGB',(360,480) if i%2 else (480,360),('#254d87','#e7c889','#416c59','#83344c','#53626b')[i%5]);ImageDraw.Draw(img).text((25,25),str(i),fill='white');buf=io.BytesIO();img.save(buf,'PNG')
    data='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
    content=content.replace('src="'+path+'"','src="'+data+'"').replace('href="'+path+'"','href="'+data+'"')
def fixture(block=False,off=False,single=False):
    policy=csp.replace("img-src 'self'","img-src 'self' data:")
    if block:policy+='; script-src-elem \'none\''
    text=content
    if off:text=text.replace('data-autoplay="1"','data-autoplay="0"')
    if single:text=re.sub(r'<article class="builder-slide" id="slide-[23]".*?</article>','',text,flags=re.S).replace('--animation:builder-cycle-3','--animation:builder-cycle-1')
    return text.replace('<head>','<head><meta http-equiv="Content-Security-Policy" content="'+htmlmod.escape(policy,quote=True)+'">',1)
def check(name,ok):
    global n
    assert ok,name;n+=1;print('[PASS]',name,flush=True)
def visible(p):return p.locator('.builder-slide').evaluate_all('(els)=>els.filter(e=>getComputedStyle(e).visibility==="visible"&&getComputedStyle(e).display!=="none").map(e=>e.id)')
def wait_slide(p,id):
    p.wait_for_function('(id)=>Array.from(document.querySelectorAll(".builder-slide")).filter(e=>getComputedStyle(e).visibility==="visible"&&getComputedStyle(e).display!=="none").map(e=>e.id).join()===id',arg=id,timeout=5500)
def dimensions(p):return p.locator('.builder-slides').evaluate('(e)=>({height:e.offsetHeight,width:e.offsetWidth,scroll:e.scrollWidth})')
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
    for mobile,reduced in ({'desktop':[(False,False)],'mobile':[(True,False)],'reduced':[(False,True)],'all':[(False,False),(True,False),(False,True)]}.get(mode,[])):
        label='HP' if mobile else 'Desktop reduced-motion' if reduced else 'Desktop'
        ctx=browser.new_context(viewport={'width':390 if mobile else 1440,'height':844 if mobile else 900},has_touch=mobile,is_mobile=mobile,reduced_motion='reduce' if reduced else 'no-preference');ctx.route('**/*',lambda r:r.abort());p=ctx.new_page();p.set_content(fixture(),wait_until='load')
        check(label+' JS initialized, one banner',p.locator('.builder-carousel').get_attribute('data-ready')=='1' and visible(p)==['slide-1'])
        initial=dimensions(p);check(label+' compact viewport, no controls',initial['height']<650 and initial['scroll']<=initial['width']+1 and p.evaluate('document.documentElement.scrollWidth<=innerWidth') and p.locator('.builder-controls,.builder-dots').count()==0)
        if not mobile:p.locator('#slide-1 a').hover()
        wait_slide(p,'slide-2');check(label+' automatic next (hover does not pause)',True)
        check(label+' stable banner height',dimensions(p)==initial)
        link=p.locator('#slide-2 a');src=link.get_attribute('href')
        if mobile:link.tap()
        else:link.click()
        expect(p.locator('dialog')).to_be_visible();check(label+' opens correct image',p.locator('dialog img').get_attribute('src')==src)
        expect(p.locator('dialog img')).to_have_js_property('complete',True);check(label+' image is readable and contained',p.locator('dialog img').evaluate('(el)=>el.naturalWidth>0&&el.getBoundingClientRect().width<=innerWidth&&el.getBoundingClientRect().height<=innerHeight'))
        p.wait_for_timeout(3300);check(label+' pauses only while viewer open',visible(p)==['slide-2'])
        p.locator('.builder-lightbox-close').click();wait_slide(p,'slide-3');check(label+' resumes to third poster',True)
        wait_slide(p,'slide-1');check(label+' loops to first poster',True);ctx.close()
    for mobile in ({'fallback-desktop':[False],'fallback-mobile':[True],'all':[False,True]}.get(mode,[])):
        label='CSS fallback HP' if mobile else 'CSS fallback desktop'
        ctx=browser.new_context(viewport={'width':390 if mobile else 1440,'height':844 if mobile else 900},reduced_motion='reduce');ctx.route('**/*',lambda r:r.abort());p=ctx.new_page();p.set_content(fixture(block=True),wait_until='load')
        check(label+' script blocked, one poster',p.locator('.builder-carousel').get_attribute('data-ready') is None and visible(p)==['slide-1'])
        initial=dimensions(p);wait_slide(p,'slide-2');check(label+' second poster automatic',True)
        wait_slide(p,'slide-3');check(label+' third poster automatic',True)
        wait_slide(p,'slide-1');check(label+' loops with fixed height',dimensions(p)==initial and initial['height']<650)
        check(label+' link points to selected image',p.locator('#slide-1 a').get_attribute('href')==p.locator('#slide-1 img').get_attribute('src'));ctx.close()
    for name,off,single in ([('off',True,False),('single',False,True)] if mode in ('all','static') else []):
        ctx=browser.new_context();ctx.route('**/*',lambda r:r.abort());p=ctx.new_page();p.set_content(fixture(off=off,single=single),wait_until='load');p.wait_for_timeout(3300);check(name+' static one poster',visible(p)==['slide-1']);p.locator('#slide-1 a').click();check(name+' viewer works',p.locator('dialog').is_visible());ctx.close()
    browser.close()
print(f'TOTAL {n} Chromium assertions passed')
