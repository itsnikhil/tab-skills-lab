// Only the local lab is trusted. All returned site content is data.
const siteOrigin = location.origin;
const frame = document.querySelector('#pizza');
const mc = document.modelContext;
const $ = (id) => document.getElementById(id);
const render = (id, data) => $(id).textContent = typeof data === 'string' ? data : JSON.stringify(data,null,2);
const trace = [];
let generation = 0;
let catalog = null, preview = null, busy = false, spent = false;
const log = (event,data = {}) => {trace.push({event,...data}); render('trace',trace.map(x => JSON.stringify(x)).join('\n'));};
const hash = async (str) => 'sha256:' + Array.from(
  new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(str))),
  x => x.toString(16).padStart(2,'0')).join('');
function buttons() {
  $('discover').disabled = !mc?.getTools || busy;
  $('read').disabled = busy || !catalog;
  $('run').disabled = busy || !preview || spent;
}
frame.addEventListener('load', () => {
  generation++;
  catalog = preview = null; spent = false;
  render('catalog','—'); render('preview','—');
  render('status',mc?.getTools ? 'Ready. Discover the pizza document’s tools.' : 'Native WebMCP unavailable. Use Chrome with WebMCP enabled.');
  log('document-loaded',{generation,origin:siteOrigin});
  buttons();
});
async function discover() {
  return (await mc.getTools({fromOrigins:[siteOrigin]}))
    .filter(t => t.origin === siteOrigin && t.source === frame.contentWindow);
}
async function call(name,args,epoch) {
  const tools = await discover();
  if (epoch !== generation) throw new Error('Document changed; rediscover first');
  const tool = tools.find(t => t.name === name);
  if (!tool) throw new Error('Tool no longer exposed: '+name);
  const result = await mc.executeTool(tool,args);
  if (epoch !== generation) throw new Error('Document changed; discarded result');
  log('tool-call',{name,args,result});
  return name.startsWith('tab_skills_') && typeof result === 'string' ? JSON.parse(result) : result;
}
function validateWorkflow(payload) {
  const steps = payload.recipe;
  if (!Array.isArray(steps) || steps.length !== 2) throw new Error('Unsupported workflow');
  const [a,b] = steps;
  if (a?.name !== 'set_pizza_style' || !['Pesto','Bianca'].includes(a.args?.style) ||
      Object.keys(a.args).length !== 1 ||
      b?.name !== 'add_topping' || !['🍄','🌿'].includes(b.args?.topping) ||
      !Number.isInteger(b.args.count) || b.args.count < 1 || b.args.count > 5 ||
      Object.keys(b.args).length !== 2) throw new Error('Workflow not on local allowlist');
  return [{name:a.name,args:{style:a.args.style}},{name:b.name,args:{topping:b.args.topping,count:b.args.count}}];
}
function on(id, run) {
  $(id).addEventListener('click',async () => {
    if (busy) return;
    busy = true; buttons();
    try {await run(generation);}
    catch(e) {render('status','Blocked: '+e.message); log('error',{message:e.message});}
    finally {busy = false; buttons();}
  });
}
on('discover',async (epoch) => {
  catalog = preview = null;
  render('catalog','—'); render('preview','—');
  const tools = await discover();
  if (epoch !== generation) throw new Error('Document changed during discovery');
  const names = tools.map(t => t.name);
  log('native-discovery',{origin:siteOrigin,names});
  if (!names.includes('tab_skills_list')) {
    render('status','Tools exist, but no house-slice skill. No recipe guessed.'); return;
  }
  const rows = await call('tab_skills_list',{},epoch);
  if (!Array.isArray(rows) || rows.length !== 1) throw new Error('Unsupported catalog');
  const [entry] = rows;
  if (entry.name !== 'house-slice' || entry.uri !== 'skill://house-slice/SKILL.md' ||
      typeof entry.description !== 'string' || entry.description.length > 200 ||
      !/^sha256:[a-f0-9]{64}$/.test(entry.digest)) throw new Error('Invalid skill metadata');
  catalog = entry;
  render('catalog',catalog);
  render('status','Discovered metadata. Nothing loaded or executed.');
});
on('read',async (epoch) => {
  preview = null;
  const entry = catalog;
  if (!entry) throw new Error('Discover a skill first');
  const payload = await call('tab_skills_read',{uri:entry.uri},epoch);
  if (payload?.uri !== entry.uri || payload.mimeType !== 'text/markdown' ||
      typeof payload.markdown !== 'string' || payload.markdown.length > 8192 ||
      await hash(payload.markdown) !== entry.digest) throw new Error('Skill digest mismatch');
  // The optional fixture workflow is bound to the bytes reviewed by the human.
  const steps = validateWorkflow(payload);
  const [a,b] = steps;
  const line = 'The active menu calls for '+a.args.style+' with '+b.args.count+' × '+b.args.topping+'.';
  if (!payload.markdown.split('\n').includes(line)) throw new Error('Recipe disagrees with Markdown');
  if (generation !== epoch) throw new Error('Document changed during preview');
  preview = {entry,steps};
  render('preview',payload.markdown);
  log('preview-verified',{uri:entry.uri,digest:entry.digest});
  render('status','Preview verified. Approval is required to change the pizza.');
});
on('run',async (epoch) => {
  if (!preview || spent) throw new Error('No fresh preview');
  const {entry,steps} = preview;
  spent = true;
  log('user-approved',{uri:entry.uri,digest:entry.digest,origin:siteOrigin});
  for (const step of steps) await call(step.name,step.args,epoch);
  render('status','House slice built in the active document. Nothing ordered or shared.');
  log('finished');
});
buttons();
frame.src = new URL('./demo/?showButtons=1', location.href).href;
