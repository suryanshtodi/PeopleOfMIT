// Small pool around worker.js. `run(op, args, transfer)` resolves with the worker's answer.
const n=Math.max(1,Math.min(3,(navigator.hardwareConcurrency||4)-2)),pool=[],wait=new Map();let seq=0;
function boot(){for(let i=0;i<n;i++){const w=new Worker(new URL('./worker.js',import.meta.url),{type:'module'});w.load=0;
  w.onmessage=e=>{const p=wait.get(e.data.id);wait.delete(e.data.id);w.load--;e.data.err?p.no(Error(e.data.err)):p.ok(e.data.out);};
  w.onerror=e=>console.error('world worker',e.message);pool.push(w);}}
export function run(op,args,move=[]){if(!pool.length)boot();
  return new Promise((ok,no)=>{const id=++seq,w=pool.reduce((a,b)=>b.load<a.load?b:a);w.load++;wait.set(id,{ok,no});w.postMessage({id,op,args},move);});}
