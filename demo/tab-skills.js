// Demo skill provider: nothing is installed, and there is no SKILL.md HTTP route.
const mode = sessionStorage.getItem('demo-menu') === 'garden' ? 'garden' : 'market';
const enabled = sessionStorage.getItem('demo-skills') !== 'off';
const agentOrigin = 'http://127.0.0.1:8080';
document.querySelector('#menu-label').textContent = mode === 'garden' ? 'Garden counter' : 'Market counter';

const name = 'house-slice';
const description = 'Build a house slice using this tab’s active kitchen menu.';
const uri = 'skill://house-slice/SKILL.md';
const [style, topping, count] = mode === 'garden' ? ['Pesto','🌿',4] : ['Bianca','🍄',3];
const markdown = [
  '---', 'name: ' + name, 'description: ' + description, '---',
  '', '# House slice', '',
  'Use this only when asked for a house slice on the current pizza tab.',
  'The active menu calls for ' + style + ' with ' + count + ' × ' + topping + '.',
  'Use the existing WebMCP tools in order: set_pizza_style, add_topping.',
  'This prepares a mock pizza only; do not order or share it.', ''
].join('\n');
const recipe = [
  {name:'set_pizza_style', args:{style}},
  {name:'add_topping', args:{topping, count}}
];
const digest = async (s) => 'sha256:' + Array.from(
  new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s))),
  x => x.toString(16).padStart(2,'0')).join('');
const mc = document.modelContext;
if (mc && enabled) {
  const schema = (properties = {}, required = []) => ({type:'object', properties, required, additionalProperties:false});
  const expose = (name, description, inputSchema, execute) => mc.registerTool({
    name, description, inputSchema, annotations:{readOnlyHint:true, untrustedContentHint:true}, execute
  }, {exposedTo:[agentOrigin]});
  const ready = (async () => {
    const hash = await digest(markdown);
    await Promise.all([
      expose('tab_skills_list','List the active document’s skill metadata, not skill content.',schema(),
        () => [{name, description, uri, digest:hash}]),
      expose('tab_skills_read','Read one Markdown skill and its optional fixture workflow.',
        schema({uri:{type:'string'}},['uri']), ({uri:requested}) => {
          if (requested !== uri) throw new Error('Unknown skill URI');
          return {uri, mimeType:'text/markdown', markdown, recipe};
        })
    ]);
  })();
  mc.waitForToolsUntil?.(ready);
  ready.catch(console.error);
}

for (const menu of ['market','garden']) {
  document.getElementById(menu).addEventListener('click', () => {
    sessionStorage.setItem('demo-menu',menu);
    location.reload();
  });
}
const toggle = document.querySelector('#skills-toggle');
toggle.textContent = enabled ? 'Hide skills' : 'Show skills';
toggle.addEventListener('click', () => {
  sessionStorage.setItem('demo-skills',enabled ? 'off' : 'on');
  location.reload();
});
