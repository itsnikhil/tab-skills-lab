"""External test driver. It never injects a modelContext implementation."""
import argparse
import json
from pathlib import Path
import threading
from urllib.request import urlopen
from urllib.error import HTTPError
from importlib.metadata import version

from playwright.sync_api import sync_playwright, expect
from serve import create_servers

parser = argparse.ArgumentParser()
parser.add_argument('--chrome', required=True, help='Chrome 160+ executable path')
parser.add_argument('--proof', type=Path, default=Path('proof'))
args = parser.parse_args()
args.proof.mkdir(exist_ok=True, parents=True)
servers = create_servers()
for server in servers:
    threading.Thread(target=server.serve_forever, daemon=True).start()
agent_origin = 'http://127.0.0.1:8080'
site_url = 'http://127.0.0.1:8081/demo/?showButtons=1'
external_requests = []
http_requests = []

def try_url(url):
    try:
        with urlopen(url, timeout=3) as r:
            return r.status
    except HTTPError as e:
        return e.code

def state(frame):
    return frame.locator('#pizza-container').evaluate("""pizza => ({
      size: document.querySelector('#size-text').textContent,
      crust: document.documentElement.style.getPropertyValue('--crust'),
      toppings: [...pizza.querySelectorAll('.topping')].map(e => e.dataset.emoji)
    })""")

def events(page):
    return [json.loads(line) for line in page.locator('#trace').inner_text().splitlines()]

def perform(page, menu):
    frame = page.frame_locator('#pizza')
    menu_label = menu.capitalize() + ' counter'
    expect(frame.locator('#menu-label')).to_have_text(menu_label)
    baseline = state(frame)
    page.locator('#discover').click()
    expect(page.locator('#status')).to_contain_text('Discovered metadata')
    entry = json.loads(page.locator('#catalog').inner_text())
    assert 'markdown' not in entry
    assert state(frame) == baseline and page.locator('#run').is_disabled()
    assert 'tab_skills_read' not in [e.get('name') for e in events(page) if e['event']=='tool-call']
    page.locator('#read').click()
    expect(page.locator('#status')).to_contain_text('Preview verified')
    assert state(frame) == baseline
    preview = page.locator('#preview').inner_text()
    page.locator('#run').click()
    expect(page.locator('#status')).to_contain_text('House slice built')
    assert page.locator('#run').is_disabled()
    assert state(frame) == ({
        'size':'Medium','crust':'#e6c27b','toppings':['🍄']*3
    } if menu == 'market' else {
        'size':'Medium','crust':'#c5e1a5','toppings':['🌿']*4
    })
    trace = events(page)
    approved_at = next(i for i,e in enumerate(trace) if e['event']=='user-approved')
    mutations = [(i,e) for i,e in enumerate(trace) if e.get('name') in ('set_pizza_style','add_topping')]
    assert len(mutations) == 2 and all(i > approved_at for i,_ in mutations)
    assert all(frame.url == site_url for frame in page.frames[1:])
    page.screenshot(path=args.proof / (menu+'.png'), full_page=True, animations='disabled')
    return {'catalog':entry,'markdown':preview,'before':baseline,
            'after':state(frame),'trace':trace,'siteUrl':page.frames[1].url}

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chrome, args=['--enable-features=WebMCP'])
        context = browser.new_context(viewport={'width':1300,'height':1020})
        def route_local(route):
            origin = '/'.join(route.request.url.split('/')[:3])
            if origin not in {agent_origin, 'http://127.0.0.1:8081', 'http://localhost:8080'}:
                external_requests.append(route.request.url)
                route.abort()
            else:
                http_requests.append(route.request.url)
                route.continue_()
        context.route('**/*',route_local)
        market, garden = context.new_page(), context.new_page()
        market.goto(agent_origin)
        garden.goto(agent_origin)
        garden.frame_locator('#pizza').locator('#garden').click()
        result_a = perform(market,'market')
        result_b = perform(garden,'garden')
        assert state(market.frame_locator('#pizza')) == result_a['after']
        assert result_a['siteUrl'] == result_b['siteUrl']
        a, b = result_a['catalog'], result_b['catalog']
        assert a['digest'] != b['digest']
        assert {k:v for k,v in a.items() if k!='digest'} == {k:v for k,v in b.items() if k!='digest'}
        no_skill = context.new_page()
        no_skill.goto(agent_origin)
        no_skill.frame_locator('#pizza').locator('#skills-toggle').click()
        expect(no_skill.frame_locator('#pizza').locator('#skills-toggle')).to_have_text('Show skills')
        no_skill.locator('#discover').click()
        expect(no_skill.locator('#status')).to_contain_text('no house-slice skill')
        assert no_skill.locator('#read').is_disabled() and no_skill.locator('#run').is_disabled()
        baseline_trace = events(no_skill)
        normal_tools = next(e['names'] for e in result_a['trace'] if e['event']=='native-discovery')
        baseline_tools = next(e['names'] for e in baseline_trace if e['event']=='native-discovery')
        assert baseline_tools == [n for n in normal_tools if not n.startswith('tab_skills_')]
        assert baseline_tools and not state(no_skill.frame_locator('#pizza'))['toppings']
        no_skill.screenshot(path=args.proof/'no-skill.png', full_page=True)
        # Same agent files via a different origin; the pizza page did not expose to it.
        wrong = context.new_page()
        wrong.goto('http://localhost:8080')
        expect(wrong.frame_locator('#pizza').locator('#menu-label')).to_contain_text('counter')
        wrong.locator('#discover').click()
        expect(wrong.locator('#status')).to_contain_text('no house-slice skill')
        wrong_trace = events(wrong)
        assert next(e['names'] for e in wrong_trace if e['event']=='native-discovery') == baseline_tools
        # Negative integrity fixture: change the read payload after the list hash is made.
        altered = context.new_page()
        def modified_source(route):
            source = (Path(__file__).parent / 'demo' / 'tab-skills.js').read_text()
            needle = 'return {uri, mimeType:\'text/markdown\', markdown, recipe};'
            assert source.count(needle) == 1
            body = source.replace(needle, needle.replace('markdown, recipe', 'markdown:markdown+" altered", recipe'))
            route.fulfill(content_type='text/javascript',body=body)
        altered.route('**/tab-skills.js', modified_source)
        altered.goto(agent_origin)
        altered.locator('#discover').click()
        expect(altered.locator('#status')).to_contain_text('Discovered metadata')
        altered.locator('#read').click()
        expect(altered.locator('#status')).to_contain_text('Skill digest mismatch')
        assert altered.locator('#run').is_disabled()
        assert not state(altered.frame_locator('#pizza'))['toppings']
        altered_trace = events(altered)
        # New document invalidates the previous reviewed skill and approval.
        garden.frame_locator('#pizza').locator('#market').click()
        expect(garden.frame_locator('#pizza').locator('#menu-label')).to_have_text('Market counter')
        expect(garden.locator('#status')).to_contain_text('Ready.')
        assert garden.locator('#run').is_disabled() and garden.locator('#preview').inner_text() == '—'
        assert try_url('http://127.0.0.1:8081/demo/SKILL.md') == 404
        assert try_url('http://127.0.0.1:8081/.well-known/agent-skills/index.json') == 404
        assert not any('SKILL.md' in url for url in http_requests)
        assert not external_requests, external_requests
        proof = {
            'chrome':browser.version,'playwright':version('playwright'),'native':True,
            'providerOrigin':'http://127.0.0.1:8081','hostOrigin':agent_origin,
            'checks':['list metadata only; preview and digest before approval','zero DOM mutations before approval',
                      'same document URL and skill URI, different tabs and hashes',
                      'approved WebMCP calls change real demo DOM','no skill: same ordinary tools and no mutation',
                      'non-allowlisted agent origin sees no skills','changed preview bytes blocked by digest mismatch',
                      'navigation clears prior preview and approval',
                      'no direct skill route, no browser request for Markdown, no external requests'],
            'market':result_a,'garden':result_b,'noSkill':baseline_trace,'wrongOrigin':wrong_trace,'integrityFailure':altered_trace,
            'browserHttpRequests':sorted(set(http_requests)),
        }
        (args.proof/'native-trace.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2)+'\n')
        print(f"PASS: {len(proof['checks'])} checks in Chrome {browser.version}; {args.proof / 'native-trace.json'}")
        browser.close()
finally:
    for server in servers:
        server.shutdown()
        server.server_close()
