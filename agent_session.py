"""Interactive SDK client; no recipe/planner embedded. Enter one JSON request per line."""
import argparse
import asyncio
import json
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

parser = argparse.ArgumentParser()
parser.add_argument('--chrome',required=True)
parser.add_argument('--menu',choices=['market','garden'],default='market')
parser.add_argument('--allow-demo-writes',action='store_true')
parser.add_argument('--transcript',type=Path)
args = parser.parse_args()

def output(event):
    line = json.dumps(event, ensure_ascii=False)
    print(line,flush=True)
    if args.transcript:
        with args.transcript.open('a') as f:
            f.write(line+'\n')

async def main():
    if args.transcript:
        args.transcript.write_text('')
    command = [str(Path(__file__).with_name('bridge.py')), '--chrome',args.chrome,'--menu',args.menu]
    if args.allow_demo_writes:
        command.append('--allow-demo-writes')
    async with stdio_client(StdioServerParameters(command=sys.executable,args=command)) as (rx,tx):
        async with ClientSession(rx,tx) as client:
            result = await client.initialize()
            output({'protocolVersion':result.protocolVersion,
                    'requestFormats':[{'listTools':True},{'tool':'name','args':{}},{'resource':'uri'}]})
            while line := await asyncio.to_thread(sys.stdin.readline):
                try:
                    request = json.loads(line)
                    if 'tool' in request:
                        response = await client.call_tool(request['tool'],request.get('args',{}))
                    elif 'resource' in request:
                        response = await client.read_resource(request['resource'])
                    elif request.get('listTools'):
                        response = await client.list_tools()
                    else:
                        raise ValueError('Unknown request format')
                    output({'request':request,'response':response.model_dump(mode='json',exclude_none=True)})
                except Exception as e:
                    output({'error':str(e)})

if __name__ == '__main__':
    asyncio.run(main())
