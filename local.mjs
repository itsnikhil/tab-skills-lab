import {createServer} from 'node:http';
import {readFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';

const files = new Set(['/index.html','/host.js','/pizza-skills.js','/demo/index.html','/demo/script.js','/demo/style.css']);
export async function startLab() {
  const server=createServer(async(req,res)=>{
    const pathname=new URL(req.url,'http://localhost').pathname;
    const path=pathname==='/'?'/index.html':pathname==='/demo/'?'/demo/index.html':pathname;
    if(!files.has(path)) return res.writeHead(404).end();
    try {
      const body=await readFile(fileURLToPath(new URL('./docs/lab'+path,import.meta.url)));
      const mime=path.endsWith('.js')?'text/javascript':path.endsWith('.css')?'text/css':'text/html';
      res.writeHead(200,{'content-type':mime+'; charset=utf-8'}).end(body);
    } catch { res.writeHead(500).end(); }
  });
  await new Promise((resolve,reject)=>server.on('error',reject).listen(0,'127.0.0.1',resolve));
  return {server,url:'http://127.0.0.1:'+server.address().port};
}
if (process.argv[1]===fileURLToPath(import.meta.url)) console.log((await startLab()).url);
