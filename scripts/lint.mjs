// Checks the syntax of every script the site, the servers and the tests are made of.
import {execFile} from 'node:child_process';
import {readdir} from 'node:fs/promises';
import {availableParallelism} from 'node:os';
import {fileURLToPath} from 'node:url';
import {promisify} from 'node:util';

const root=fileURLToPath(new URL('../',import.meta.url)),run=promisify(execFile);
const list=async(folder,recursive)=>(await readdir(root+folder,{recursive,withFileTypes:true}))
 .filter(e=>e.isFile()&&/\.m?js$/.test(e.name)).map(e=>`${e.parentPath}/${e.name}`);
const files=(await Promise.all([list('.',false),...['game','shared','scripts','cloudflare','campus','tests'].map(f=>list(f,true))])).flat();
const queue=[...files];let failed=0;
await Promise.all(Array.from({length:Math.min(8,availableParallelism())},async()=>{
 for(let file;file=queue.pop();)await run(process.execPath,['--check',file]).catch(e=>{failed++;console.error(e.stderr);});
}));
console.log(failed?`${failed} of ${files.length} files have errors`:`${files.length} files checked`);
process.exitCode=failed?1:0;
