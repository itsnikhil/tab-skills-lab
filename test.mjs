import assert from 'node:assert/strict';
import {chromium} from 'playwright';
import {startLab} from './local.mjs';
import {writeFile} from 'node:fs/promises';

const chrome = process.argv[2] || process.env.CHROME;
if(!chrome) throw Error('Provide the Chrome for Testing executable path');
const lab = await startLab();
const browser = await chromium.launch({executablePath:chrome,args:['--enable-features=WebMCP']});
const results=[];
try {
  for (const menu of ['market','garden']) {
    const page=await browser.newPage();
    page.on('pageerror',e=>console.error('page error',e));
    page.on('console',m=>m.type()==='error'&&console.error(m.text()));
    await page.goto(lab.url);
    const iframe=page.frameLocator('#pizza');
    if(menu==='garden') await iframe.locator('#garden').click();
    await page.getByText('Ready: the pizza page hosts the Skills Extension.').waitFor();
    await page.locator('#discover').click();
    try { await page.getByText('Discovered standard MCP skill metadata.').waitFor({timeout:8000}); } catch (e) { console.error(await page.locator('#status').textContent(),await page.locator('#trace').textContent()); throw e; }
    const data=JSON.parse(await page.locator('#catalog').textContent())[0];
    await page.locator('#read').click();
    await page.getByText('Preview verified by SkillsClient. Approval required.').waitFor({timeout:12000});
    const md=await page.locator('#preview').textContent();
    const count=()=>iframe.locator('#pizza-container .topping').count();
    assert.equal(await count(),0);
    await page.locator('#run').click();
    await page.getByText('Built the mock pizza. Nothing ordered or shared.').waitFor();
    assert.equal(await count(),menu==='market'?3:4);
    const trace=(await page.locator('#trace').textContent()).split('\n').map(x=>JSON.parse(x));
    const methods=trace.map(item=>item.method);
    for(const method of ['server/discover','skills/list','skills/get','resources/read'])
      assert(methods.includes(method),method);
    const providerTools=await page.evaluate(async()=>{
      const frame=document.querySelector('#pizza');
      return (await document.modelContext.getTools({fromOrigins:[location.origin]}))
        .filter(tool=>tool.source===frame.contentWindow).map(tool=>tool.name);
    });
    assert(providerTools.includes('mcp_exchange'));
    assert(!providerTools.includes('tab_skills_list')&&!providerTools.includes('tab_skills_read'));
    results.push({menu,data,md,trace,providerTools,toppings:await count()});
    if(menu==='garden') await page.screenshot({path:'garden-proof.png'});
    await iframe.locator('#skills-toggle').click();
    await iframe.getByRole('button',{name:'Show skills'}).waitFor();
    await page.locator('#discover').click();
    await page.getByText('This tab has no skill. Nothing built.').waitFor({timeout:10000});
    assert.equal(await count(),0);
    assert(await page.locator('#run').isDisabled());
    results.at(-1).hiddenSkillDenied=true;
    await page.close();
  }
  const [market,garden]=results;
  assert.equal(market.data.uri,garden.data.uri);
  assert.notEqual(market.data.resources[0].digest,garden.data.resources[0].digest);
  assert.equal((await fetch(lab.url+'/demo/SKILL.md')).status,404);
  await writeFile('browser-proof.json',JSON.stringify({browser:browser.version(),results},null,2));
  console.log('PASS: official browser SDK extension, native WebMCP, two recipes, verified bytes, no custom skill method, approval before canvas change');
} finally {
  await browser.close();
  lab.server.close();
}
