import assert from 'node:assert/strict';
import {height} from '../movement.mjs';
import {BUGGY_SPEED_MPS} from '../campus-data.mjs';
import {sampleBuggy,BUGGY_CYCLE_SEC,BUGGY_STOP_WORLD,transit,updateRider} from '../buggy.mjs';

for(const a of BUGGY_STOP_WORLD)for(const b of BUGGY_STOP_WORLD){
  if(a!==b)assert.ok(Math.hypot(a.wx-b.wx,a.wz-b.wz)>16,'Overlapping boarding zones');
}
const stops=new Set();
let prev=sampleBuggy(0,-.02);
for(let t=0;t<BUGGY_CYCLE_SEC;t+=.02){
  const b=sampleBuggy(0,t);
  assert.ok(Math.abs(b.y-prev.y)<.11&&b.speedMps<=BUGGY_SPEED_MPS+.001);
  assert.ok(Math.cos(b.yaw-prev.yaw)>.995);
  for(const d of [-1.15,0,1.15]){
    assert.notEqual(height(b.x+d*Math.cos(b.yaw),b.z-d*Math.sin(b.yaw),b.y),null);
  }
  if(b.stopped)stops.add(b.atStop.id);
  if(!b.stopped||b.dwellLeft>1){
    const test={x:b.x,y:b.y,z:b.z,seat:-1};
    assert.equal(transit(test,'board:0',t*1000,[]),b.stopped);
    Object.assign(test,{buggyId:0,buggySeat:0});
    assert.ok(transit(test,'alight',t*1000,[]));
    assert.equal(height(test.x,test.z,test.y),test.y);
  }
  prev=b;
}
assert.equal(stops.size,BUGGY_STOP_WORLD.length);
const people=Array.from({length:16},()=>({x:0,z:0,seat:-1}));
for(const stop of BUGGY_STOP_WORLD){
  for(const p of people){
    assert.ok(transit(p,'stop:'+stop.id,0,people));
    assert.ok(Math.hypot(p.x-stop.wx,p.z-stop.wz)<7.75);
  }
}
for(const [i,p] of people.entries()){
  assert.equal(transit(p,'board:0',0,people),false);
  assert.ok(transit(p,'stop:block16',0,people));
  assert.equal(transit(p,'board:0',0,people),i<6);
  if(i<6)assert.equal(p.buggySeat,i);
}
for(const p of people.slice(0,6))updateRider(p,11000);
assert.equal(new Set(people.map(p=>p.x+','+p.z)).size,16);
console.log('Passed full loop at 50 Hz, '+stops.size+' stops, six passengers, 16 concurrent arrivals.');

