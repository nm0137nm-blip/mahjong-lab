// Personal practice deck; never contributes to formal measurements.
export function makeCard(matchId,row,scene,now=Date.now()){
 const e=row?.evaluation;if(e?.status!=='ok'||row.coreLegal.length<2||!scene||!Array.isArray(scene.hand)||!row.legalChoices||!scene.rivers?.every(r=>Array.isArray(r.discards)))return null;
 // copy only the existing explicitly visible scene, never the game model
 return {schema:2,id:matchId+':'+row.sequence,hand:scene.hand.slice(),drawn:scene.drawn??null,ownWind:scene.ownWind,ownSeat:scene.ownSeat,activeSeat:scene.activeSeat,latestDiscard:scene.latestDiscard?{seat:scene.latestDiscard.seat,tile:scene.latestDiscard.tile}:null,choices:JSON.parse(JSON.stringify(row.legalChoices)),rivers:scene.rivers.map(r=>({name:r.name,wind:r.wind,tiles:r.tiles.slice(),discards:r.discards.map(d=>({tile:d.tile,tsumogiri:d.tsumogiri,riichi:d.riichi,called:d.called})),melds:r.melds.slice(),riichi:r.riichi})),dora:scene.dora.slice(),scores:scene.scores.map(s=>({name:s.name,wind:s.wind,points:s.points,rank:s.rank})),round:scene.round,honba:scene.honba,kyotaku:scene.kyotaku,remaining:scene.remaining,selfMelds:scene.selfMelds.slice(),legal:row.coreLegal.slice(),q:e.q.slice(),recommended:e.recommended,attempts:0,streak:0,due:now};
}
export function dueCards(deck,now=Date.now()){return deck.filter(c=>c.schema===2&&c.due<=now).sort((a,b)=>a.due-b.due||a.id.localeCompare(b.id));}
export function answerCard(card,action,now=Date.now()){
 if(!card.legal.includes(action)||!Number.isFinite(card.q[action]))throw Error('illegal drill answer');
 const gap=card.q[card.recommended]-card.q[action],matched=gap===0,streak=matched?card.streak+1:0;
 const days=matched?[1,3,7,14,30][Math.min(streak-1,4)]:0;
 return {gap,matched,card:{...card,attempts:card.attempts+1,streak,due:now+(days?days*86400000:600000)}};
}
