// A stdio transport shim. It does not implement MCP methods, parse recipes,
// declare capabilities, or synthesize responses. Chrome owns those things.
import readline from 'node:readline';
import {chromium} from 'playwright';
import {startLab} from './local.mjs';

const [, , chrome, menu='market']=process.argv;
if(!chrome||!['market','garden'].includes(menu)) throw Error('relay.mjs CHROME [market|garden]');
const lab=await startLab();
const browser=await chromium.launch({executablePath:chrome,args:['--enable-features=WebMCP']});
try {
  const page=await browser.newPage();
  await page.route('**/*', route=>route.request().url().startsWith(lab.url+'/')?route.continue():route.abort());
  await page.goto(lab.url);
  const pizza=page.frameLocator('#pizza');
  if(menu==='garden') await pizza.locator('#garden').click();
  await pizza.getByText(menu==='garden'?'Garden counter':'Market counter',{exact:true}).waitFor();
  await page.getByText('Ready: the pizza page hosts the Skills Extension.').waitFor();
  await page.waitForFunction(async()=> {
    const frame=document.querySelector('#pizza');
    return (await document.modelContext.getTools({fromOrigins:[location.origin]}))
      .some(tool=>(tool.source ?? tool.window)===frame.contentWindow && tool.origin===location.origin && tool.name==='mcp_exchange');
  },null,{timeout:10000});
  const input=readline.createInterface({input:process.stdin,crlfDelay:Infinity});
  for await(const line of input) {
    const message=JSON.parse(line);
    const response=await page.evaluate(payload=>window.tabSkillsExchange(payload),message);
    if(response) process.stdout.write(JSON.stringify(response)+'\n');
  }
} finally {
  await browser.close();
  lab.server.close();
}
