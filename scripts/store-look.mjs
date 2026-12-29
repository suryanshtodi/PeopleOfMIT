// Adds the avatar look of the new game to the account store used by both servers.
import {validLook} from '../shared/look.mjs';

export function withLook(store){
  const setLook=(a,look)=>{if(validLook(look))a.look=look;store.saveAccount(a);return a;};
  return {...store,setLook,
    publicProfile:a=>({...store.publicProfile(a),look:a.look||''}),
    accountAction(id,body,nearShop){
      if(body.type!=='look')return store.accountAction(id,body,nearShop);
      if(!validLook(body.look))throw Error('Unknown look');
      const a=store.settle(store.getAccount(id));
      if(a.status!=='active')throw Error('Account suspended');
      return setLook(a,body.look);
    }
  };
}
