import { Client } from '@modelcontextprotocol/client';
import { SkillsClient } from '@modelcontextprotocol/client/ext/skills';

const $ = id => document.getElementById(id);
const frame = $('pizza');
const records = [];
let epoch = 0, client, skills, preview, reviewed, busy = false;
const log = entry => {
  records.push(entry);
  $('trace').textContent = records.map(row => JSON.stringify(row)).join('\n');
};

async function tools() {
  return (await document.modelContext.getTools({fromOrigins:[location.origin]}))
    .filter(tool => tool.source === frame.contentWindow && tool.origin === location.origin);
}

async function toolCall(name,args,generation) {
  const selected = (await tools()).find(tool => tool.name === name);
  if (!selected || generation !== epoch) throw Error('Tool missing or document changed');
  const out = await document.modelContext.executeTool(selected,args);
  if (generation !== epoch) throw Error('Document changed; result discarded');
  return out;
}

// The host doesn't implement or translate any MCP methods. Native WebMCP
// carries the client request and returns the browser server's response.
async function exchange(message) {
  const out = await toolCall('mcp_exchange',{message},epoch);
  const response = typeof out === 'string' ? JSON.parse(out) : out;
  log({method:message.method, id:message.id, returnedBy:'pizza-frame', hasResult:!!response?.result, error:response?.error?.code});
  return response;
}
window.tabSkillsExchange = exchange;

class WebMcpClientTransport {
  async start() {}
  async close() { this.onclose?.(); }
  async send(message) {
    const response = await exchange(message);
    if (response) this.onmessage?.(response);
  }
}

function buttons() {
  $('discover').disabled = busy || !document.modelContext?.getTools;
  $('read').disabled = busy || !reviewed;
  $('run').disabled = busy || !preview;
}
function bind(id,run) {
  $(id).onclick = async () => {
    if (busy) return;
    busy = true;
    buttons();
    try { await run(epoch); }
    catch (err) { $('status').textContent = 'Blocked: ' + err.message; }
    finally { busy = false; buttons(); }
  };
}
frame.addEventListener('load', () => {
  epoch++;
  client?.close().catch(console.error);
  client = skills = reviewed = preview = undefined;
  $('status').textContent = document.modelContext?.getTools ? 'Ready: the pizza page hosts the Skills Extension.' : 'Native WebMCP unavailable.';
  $('catalog').textContent = $('preview').textContent = '—';
  buttons();
});

bind('discover',async g => {
  preview = reviewed = undefined;
  $('preview').textContent = '—';
  await client?.close();
  client = new Client({name:'tab-skills-lab-ui',version:'1.0.0'},
    {versionNegotiation:{mode:{pin:'2026-07-28'}}});
  await client.connect(new WebMcpClientTransport());
  const c = new SkillsClient(client);
  if (!c.supported) throw Error('The page did not advertise the Skills Extension');
  const listing = await c.list();
  if (g !== epoch) throw Error('Document changed');
  skills = c;
  reviewed = listing.skills[0];
  $('catalog').textContent = JSON.stringify(listing.skills,null,2);
  $('status').textContent = reviewed ? 'Discovered standard MCP skill metadata.' : 'This tab has no skill. Nothing built.';
});

bind('read',async g => {
  preview = undefined;
  const { skill } = await skills.get(reviewed.uri);
  if (JSON.stringify(skill.resources) !== JSON.stringify(reviewed.resources)) throw Error('Skill changed; discover again');
  const file = await skills.read(skill);
  if (!file.verified || g !== epoch) throw Error('No verified file for this document');
  $('preview').textContent = file.text;
  const match = /^Make a mock (Bianca with 3 × 🍄|Pesto with 4 × 🌿)\.$/m.exec(file.body);
  if (!match) throw Error('Unrecognized disposable canvas fixture');
  preview = {garden:match[1].startsWith('Pesto'),skill};
  $('status').textContent = 'Preview verified by SkillsClient. Approval required.';
});

bind('run',async g => {
  const {garden,skill} = preview;
  preview = undefined;
  const refreshed = await skills.get(skill.uri);
  if (JSON.stringify(refreshed.skill.resources) !== JSON.stringify(skill.resources))
    throw Error('Recipe changed after preview');
  await toolCall('set_pizza_style',{style:garden?'Pesto':'Bianca'},g);
  await toolCall('add_topping',{topping:garden?'🌿':'🍄',count:garden?4:3},g);
  $('status').textContent = 'Built the mock pizza. Nothing ordered or shared.';
});

buttons();
frame.src = './demo/?showButtons=1';
