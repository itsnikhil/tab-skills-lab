"""Test the deployable static site at a GitHub Pages-style URL prefix."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright, expect

parser=argparse.ArgumentParser()
parser.add_argument('--chrome',required=True)
args=parser.parse_args()
BASE='/tab-skills-lab/'
class Project(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        if path.startswith(BASE): path='/' + path[len(BASE):]
        return super().translate_path(path)

server=ThreadingHTTPServer(('127.0.0.1',0),partial(Project,directory=Path(__file__).parent/'docs'))
threading.Thread(target=server.serve_forever,daemon=True).start()
origin=f'http://127.0.0.1:{server.server_port}'
try:
    with sync_playwright() as p:
        chrome=p.chromium.launch(executable_path=args.chrome,args=['--enable-features=WebMCP'])
        intro=chrome.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
        intro.goto(origin+BASE)
        expect(intro.locator('h1')).to_contain_text('Same tools.')
        assert intro.locator('img').evaluate('(img) => img.complete && img.naturalWidth > 0')
        assert intro.evaluate('document.documentElement.scrollWidth===innerWidth')
        intro.locator('video').evaluate('(v) => v.load()')
        intro.wait_for_function('document.querySelector("video").duration > 7')
        intro.screenshot(path='/tmp/tab-skills-public-mobile.png',full_page=True)
        ctx=chrome.new_context()
        outputs=[]
        for menu, count, label in [('market',3,'Bianca'),('garden',4,'Pesto')]:
            page=ctx.new_page()
            page.goto(origin+BASE)
            page.get_by_role('link',name='Try the native demo').click()
            frame=page.frame_locator('#pizza')
            if menu=='garden':
                frame.locator('#garden').click()
                expect(frame.locator('#menu-label')).to_have_text('Garden counter')
            page.locator('#discover').click()
            expect(page.locator('#status')).to_contain_text('Discovered metadata')
            page.locator('#read').click()
            expect(page.locator('#preview')).to_contain_text(label)
            assert frame.locator('.topping').count()==0
            page.locator('#run').click()
            expect(page.locator('#status')).to_contain_text('House slice built')
            expect(frame.locator('.topping')).to_have_count(count)
            assert page.frames[1].url==origin+BASE+'lab/demo/?showButtons=1'
            outputs.append((label,count))
        print('PASS native hosted:',chrome.version,outputs,'; nested path; mobile-width walkthrough')
        chrome.close()
        plain=p.chromium.launch(executable_path=args.chrome,args=['--disable-features=WebMCP'])
        pg=plain.new_page()
        pg.goto(origin+BASE+'lab/')
        expect(pg.locator('#status')).to_contain_text('Native WebMCP unavailable')
        assert pg.locator('#run').is_disabled()
        plain.close()
        print('PASS no-WebMCP path: explicit notice and no executable workflow')
finally:
    server.shutdown()
    server.server_close()
