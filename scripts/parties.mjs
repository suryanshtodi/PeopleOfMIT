const randomUUID=()=>crypto.randomUUID();
// arrive(player,others) places a player of the new game; the old one keeps its fixed grid below.
export function partyService(players,{getAccount,blocked,arrive=()=>{}},groups=new Map(),invitations=new Map()){
 const player=id=>[...players.values()].find(p=>p.id===id);
 const group=id=>[...groups.values()].find(g=>g.members.includes(id));
 function leave(id){const g=group(id);if(!g)return;g.members=g.members.filter(x=>x!==id);if(!g.members.length)groups.delete(g.id);else if(g.leader===id)g.leader=g.members[0];}
 function move(ids,room){
  if(!['plaza-1','plaza-2','plaza-3'].includes(room))throw Error('Room unavailable');
  const occupants=[...players.values()].filter(p=>p.room===room&&!ids.includes(p.id));
  const active=ids.map(player).filter(Boolean);if(occupants.length+active.length>16)throw Error('Room full; nobody was moved');
  const all=[...occupants,...active];for(let i=0;i<all.length;i++)for(let j=i+1;j<all.length;j++)if(blocked(getAccount(all[i].id),getAccount(all[j].id)))throw Error('This room cannot accommodate the party');
  const positions=[];for(let i=0;i<100&&positions.length<active.length;i++){const pos={x:(i%10)*1.2-5.4,z:Math.floor(i/10)*1.2-5.4};if([...occupants,...positions].every(p=>Math.hypot(p.x-pos.x,p.z-pos.z)>=1))positions.push(pos);}
  if(positions.length!==active.length)throw Error('No safe arrival space; nobody was moved');
  active.forEach((p,i)=>Object.assign(p,{room,epoch:randomUUID(),...positions[i],y:.6,seat:-1,dx:0,dz:0,vy:0}));
  active.forEach((p,i)=>arrive(p,[...occupants,...active.slice(0,i)]));
 }
 function state(id){const g=group(id);return {party:g||null,invitations:[...invitations.values()].filter(i=>i.target===id&&i.expires>Date.now()&&!blocked(getAccount(id),getAccount(i.from))),rooms:['plaza-1','plaza-2','plaza-3'].map(room=>({room,count:[...players.values()].filter(p=>p.room===room).length}))};}
 function action(id,b){
  for(const [key,i] of invitations)if(i.expires<Date.now())invitations.delete(key);
  if(b.type==='create'){if(group(id))throw Error('Already in a party');const g={id:randomUUID(),leader:id,members:[id]};groups.set(g.id,g);}
  else if(b.type==='invite'){const g=group(id),other=getAccount(Number(b.target));if(!g||g.leader!==id||!other||!getAccount(id).friends.includes(other.id)||blocked(getAccount(id),other))throw Error('Invite an unblocked friend as party leader');const i={id:randomUUID(),party:g.id,from:id,target:other.id,expires:Date.now()+60000};invitations.set(i.id,i);}
  else if(b.type==='accept'){const i=invitations.get(b.invite),g=i&&groups.get(i.party);if(!i||i.target!==id||i.expires<Date.now()||!g||group(id))throw Error('Invitation unavailable');if(g.members.some(member=>blocked(getAccount(id),getAccount(member))))throw Error('Party unavailable');if(g.members.length>=16)throw Error('Party full');g.members.push(id);invitations.delete(i.id);}
  else if(b.type==='leave')leave(id);
  else if(b.type==='move'){const g=group(id);if(g&&g.leader!==id)throw Error('Only the party leader can move the party');move(g?g.members:[id],b.room);}
  else if(b.type==='joinFriend'){const friend=player(Number(b.target));if(group(id))throw Error('Leave your party before joining a friend');if(!friend||!getAccount(id).friends.includes(friend.id)||getAccount(friend.id).offline||blocked(getAccount(id),getAccount(friend.id)))throw Error('Friend is not joinable');move([id],friend.room);}
  else throw Error('Unknown party action');return state(id);
 }
 return {state,action,leave,onBlock(id,target){const g=group(id);if(g?.members.includes(target))leave(id);for(const [key,i] of invitations)if((i.from===id&&i.target===target)||(i.from===target&&i.target===id))invitations.delete(key);}};
}
