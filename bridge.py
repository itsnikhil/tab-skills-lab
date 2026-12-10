"""Optional standard MCP stdio bridge. No MCP Skills Extension negotiation."""
import argparse
from contextlib import asynccontextmanager
import json
import re
import threading
import asyncio

from mcp.server.fastmcp import Context, FastMCP
from playwright.async_api import async_playwright, expect

from serve import create_servers

AGENT = 'http://127.0.0.1:8080'
PROVIDER = 'http://127.0.0.1:8081'
SKILL = 'skill://house-slice/SKILL.md'
parser = argparse.ArgumentParser()
parser.add_argument('--chrome',required=True)
parser.add_argument('--menu',choices=['market','garden'],default='market')
parser.add_argument('--allow-demo-writes', action='store_true',
                    help='Explicitly allow only the two reviewed pizza canvas actions')
settings = None

@asynccontextmanager
async def lifespan(server):
    servers = create_servers()
    for listener in servers:
        threading.Thread(target=listener.serve_forever,daemon=True).start()
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=settings.chrome,
                                             args=['--enable-features=WebMCP'])
            page = await browser.new_page()
            async def local_only(route):
                if '/'.join(route.request.url.split('/')[:3]) in (AGENT, PROVIDER):
                    await route.continue_()
                else:
                    await route.abort()
            await page.route('**/*',local_only)
            await page.goto(AGENT,timeout=10000)
            if settings.menu == 'garden':
                iframe = page.frame_locator('#pizza')
                await iframe.locator('#garden').click()
                await expect(iframe.locator('#menu-label')).to_have_text('Garden counter')
            data = {'page':page,'browser':browser.version,'lock':asyncio.Lock(),
                    'entry':None,'steps':[],'generation':0,'completed':0}
            def on_nav(frame):
                data.update(entry=None,steps=[],generation=data['generation']+1,completed=0)
            page.on('framenavigated',on_nav)
            yield data
            await browser.close()
    finally:
        for listener in servers:
            listener.shutdown()
            listener.server_close()

mcp = FastMCP('Browser-local pizza skills',lifespan=lifespan,
              instructions='For this mock pizza task, discover the active tab skill, read its resource, '
                           'then choose exact WebMCP calls from the recipe only if the user requested '
                           'a local pizza build. Do not assume a recipe or share/order anything.')

def state(ctx):
    return ctx.request_context.lifespan_context

async def native(page, name=None, arguments=None):
    return await page.evaluate("""async ({origin,name,args}) => {
      const mc = document.modelContext;
      if (!mc?.getTools) throw new Error('Native WebMCP not enabled');
      const frame = document.querySelector('#pizza');
      const tools = (await mc.getTools({fromOrigins:[origin]}))
        .filter(t => t.origin === origin && t.source === frame.contentWindow);
      if (!name) return tools.map(t => ({name:t.name, description:t.description, inputSchema:t.inputSchema}));
      const tool = tools.find(t => t.name === name);
      if (!tool) throw new Error('Tool not exposed by active frame');
      return mc.executeTool(tool,args);
    }""", {'origin':PROVIDER,'name':name,'args':arguments or {}})

@mcp.tool()
async def list_tab_skills(ctx: Context) -> dict:
    """Discover skill metadata from the live browser document."""
    s = state(ctx)
    async with s['lock']:
        page = s['page']
        await page.locator('#discover').click()
        await expect(page.locator('#status')).to_contain_text('Discovered metadata')
        entry = json.loads(await page.locator('#catalog').inner_text())
        s.update(entry=entry,steps=[],completed=0)
        return {'sourceOrigin':PROVIDER,'chrome':s['browser'],'skills':[entry]}

@mcp.resource(SKILL, mime_type='text/markdown')
async def read_house_slice() -> str:
    """Load the active browser tab's verified Markdown, not a filesystem copy."""
    s = state(mcp.get_context())
    async with s['lock']:
        if not s['entry']:
            raise ValueError('List skills before reading')
        epoch = s['generation']
        page = s['page']
        await page.locator('#read').click()
        await expect(page.locator('#status')).to_contain_text('Preview verified')
        markdown = await page.locator('#preview').text_content()
        match = re.search(r'^The active menu calls for (Pesto|Bianca) with ([1-5]) × (🍄|🌿)\.$',
                          markdown, re.MULTILINE)
        if not match or epoch != s['generation']:
            raise ValueError('Skill changed, or workflow is not recognized')
        style,count,topping = match.groups()
        s['steps'] = [
            ('set_pizza_style',{'style':style}),
            ('add_topping',{'topping':topping,'count':int(count)})
        ]
        return markdown

@mcp.tool()
async def call_pizza_webmcp(tool: str, arguments: dict, ctx: Context) -> dict:
    """Call one named pizza WebMCP tool with exact arguments from the previewed skill."""
    s = state(ctx)
    async with s['lock']:
        if not settings.allow_demo_writes:
            raise ValueError('Server started read-only; local mutation not approved')
        index = s['completed']
        if index >= len(s['steps']) or s['steps'][index] != (tool,arguments):
            raise ValueError('Call is not the next allowed step from the preview')
        epoch = s['generation']
        out = await native(s['page'],tool,arguments)
        if epoch != s['generation']:
            raise ValueError('Document changed during tool execution')
        s['completed'] += 1
        return {'webmcpTool':tool,'result':out}

@mcp.tool()
async def get_pizza_preview(ctx: Context) -> dict:
    """Read visible state from the mock pizza canvas without changing it."""
    s = state(ctx)
    async with s['lock']:
        return await s['page'].frame_locator('#pizza').locator('#pizza-container').evaluate(
            """pizza => ({
                crust: document.documentElement.style.getPropertyValue('--crust'),
                toppings: [...pizza.querySelectorAll('.topping')].map(e => e.dataset.emoji)
            })""")

if __name__ == '__main__':
    settings = parser.parse_args()
    mcp.run(transport='stdio')
