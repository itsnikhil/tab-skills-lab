"""Independent SDK client tests standard MCP framing and runtime resource bytes."""
import argparse
import asyncio
import json
import re
import sys
from hashlib import sha256
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

parser = argparse.ArgumentParser()
parser.add_argument('--chrome',required=True)
parser.add_argument('--proof',type=Path,default=Path('proof'))
args = parser.parse_args()

def value(result):
    assert not result.isError, result
    return result.structuredContent if result.structuredContent is not None else json.loads(result.content[0].text)

async def prove(allow):
    async with stdio_client(StdioServerParameters(command=sys.executable,args=[
        str(Path(__file__).with_name('bridge.py')), '--chrome', args.chrome,'--menu','garden',
        *(['--allow-demo-writes'] if allow else [])
    ])) as (incoming,outgoing):
        async with ClientSession(incoming,outgoing) as c:
            info = await c.initialize()
            catalog = value(await c.call_tool('list_tab_skills'))
            entry, = catalog['skills']
            assert catalog['sourceOrigin'] == 'http://127.0.0.1:8081'
            assert 'markdown' not in entry
            assert (await c.call_tool('call_pizza_webmcp',
                    {'tool':'set_pizza_style','arguments':{'style':'Pesto'}})).isError
            resource = await c.read_resource(entry['uri'])
            part, = resource.contents
            assert part.mimeType == 'text/markdown'
            assert 'sha256:'+sha256(part.text.encode()).hexdigest() == entry['digest']
            match = re.search(r'^The active menu calls for (\w+) with (\d+) × (\S+)\.$',
                              part.text,re.MULTILINE)
            style, count, topping = match.groups()
            first = {'tool':'set_pizza_style','arguments':{'style':style}}
            second = {'tool':'add_topping','arguments':{'topping':topping,'count':int(count)}}
            assert (await c.call_tool('call_pizza_webmcp',second)).isError
            before = value(await c.call_tool('get_pizza_preview'))
            assert not before['toppings']
            if allow:
                output = [value(await c.call_tool('call_pizza_webmcp',step)) for step in (first,second)]
                assert (await c.call_tool('call_pizza_webmcp',second)).isError
            else:
                assert (await c.call_tool('call_pizza_webmcp',first)).isError
                output = ['Rejected: read-only server; verified preview granted no write permission']
            after = value(await c.call_tool('get_pizza_preview'))
            assert after == ({'crust':'#c5e1a5','toppings':['🌿']*4} if allow else before)
            return {'mode':'approved-local-writes' if allow else 'read-only',
                    'protocolVersion':info.protocolVersion,'catalog':catalog,
                    'requests':['initialize','tools/call:list_tab_skills','resources/read:'+entry['uri'],
                                'tools/call:call_pizza_webmcp','tools/call:get_pizza_preview'],
                    'rejectedBeforeRead':True,'rejectedOutOfOrder':True,
                    'markdown':part.text,'plannedCalls':[first,second],'outputs':output,
                    'before':before,'after':after}

async def main():
    results = [await prove(allow) for allow in (False,True)]
    args.proof.mkdir(parents=True,exist_ok=True)
    (args.proof/'mcp-trace.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    print('PASS: independent MCP stdio client; verified resource, read-only denial and opt-in end-to-end mutation.')

if __name__ == '__main__':
    asyncio.run(main())
