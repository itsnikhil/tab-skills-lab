import assert from 'node:assert/strict';
import {Client} from '@modelcontextprotocol/client';
import {SkillsClient} from '@modelcontextprotocol/client/ext/skills';
import {StdioClientTransport} from '@modelcontextprotocol/client/stdio';
import {fileURLToPath} from 'node:url';

const chrome=process.argv[2]||process.env.CHROME;
if(!chrome) throw Error('Provide Chrome executable');
const client=new Client({name:'independent-stdio-test',version:'1.0.0'},
  {versionNegotiation:{mode:{pin:'2026-07-28'},probe:{timeoutMs:15000}}});
await client.connect(new (class RelayTransport extends StdioClientTransport {})({
  command:process.execPath,args:[fileURLToPath(new URL('./relay.mjs',import.meta.url)),chrome,'garden'],
  stderr:'inherit'
}),{timeout:20000});
try {
  const skills=new SkillsClient(client);
  assert(skills.supported);
  const {skills: entries}=await skills.list();
  assert.equal(entries.length,1);
  const {skill}=await skills.get(entries[0].uri);
  assert.deepEqual(skill,entries[0]);
  const file=await skills.read(skill);
  assert(file.verified);
  assert.match(file.text,/Pesto with 4 × 🌿/);
  console.log(JSON.stringify({passed:true,transport:'stdio → native WebMCP → browser MCP server',skill,body:file.body},null,2));
} finally {await client.close();}
