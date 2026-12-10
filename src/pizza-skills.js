import { McpServer, createMcpHandler } from '@modelcontextprotocol/server';
import { SkillsExtension, memorySkillFiles } from '@modelcontextprotocol/server/ext/skills';

const menu = sessionStorage.getItem('demo-menu') === 'garden' ? 'garden' : 'market';
const enabled = sessionStorage.getItem('demo-skills') !== 'off';
const special = menu === 'garden' ? 'Pesto with 4 × 🌿' : 'Bianca with 3 × 🍄';
document.querySelector('#menu-label').textContent = menu === 'garden' ? 'Garden counter' : 'Market counter';

for (const choice of ['market', 'garden']) {
  document.querySelector('#'+choice).onclick = () => {
    sessionStorage.setItem('demo-menu', choice);
    location.reload();
  };
}
const toggle = document.querySelector('#skills-toggle');
toggle.textContent = enabled ? 'Hide skills' : 'Show skills';
toggle.onclick = () => {
  sessionStorage.setItem('demo-skills', enabled ? 'off' : 'on');
  location.reload();
};

async function install() {
  const md = `---
name: house-slice
description: Make the mock house slice for this browser tab.
---
# House slice
Make a mock ${special}.
Use set_pizza_style first, then add_topping. Do not order or share anything.
`;
  const files = enabled ? { 'house-slice/SKILL.md': md } : {};
  const catalog = await SkillsExtension.load(memorySkillFiles(files), { strict: true });
  const handler = createMcpHandler(() => {
    const server = new McpServer({name:'pizza-tab',version:'1.0.0'});
    catalog.attach(server);
    return server;
  }, {legacy:'reject',responseMode:'json',maxRequestBodySize:8192});

  async function exchange(message) {
    // In-memory Request/Response adapter, not fetch() to a URL. The SDK
    // processes the original JSON-RPC message within this pizza document.
    const body = JSON.stringify(message);
    const headers = {
      'content-type':'application/json',
      'accept':'application/json, text/event-stream',
      'mcp-method':message.method,
      'mcp-protocol-version':message.params?._meta?.['io.modelcontextprotocol/protocolVersion'] ?? '2026-07-28',
    };
    if (message.method === 'resources/read' && message.params?.uri)
      headers['mcp-name'] = message.params.uri;
    const request = new Request(new URL('/mcp',location.origin),{method:'POST',headers,body});
    const response = await handler.fetch(request);
    return response.status === 202 ? null : response.json();
  }
  await document.modelContext.registerTool({
    name:'mcp_exchange',
    description:'Relay a JSON-RPC message to the MCP Skills server in this pizza document.',
    annotations:{readOnlyHint:true},
    inputSchema:{type:'object',required:['message'],additionalProperties:false,
      properties:{message:{type:'object'}}},
    execute:({message}) => exchange(message),
  }, {exposedTo:[location.origin]});
}
if (document.modelContext) {
  const ready = install();
  document.modelContext.waitForToolsUntil?.(ready);
  ready.catch(error => console.error('MCP Skills server failed:',error));
}
