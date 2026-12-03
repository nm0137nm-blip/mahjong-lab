// Personal practice deck; never contributes to formal measurements.
export function makeCard(matchId,row,scene,now=Date.now()){
 const e=row?.evaluation;if(e?.status!=='ok'||row.coreLegal.length<2||!scene||!Array.isArray(scene.hand))return null;
 // copy only the existing explicitly visible scene, never the game model
 return {id:matchId+':'+row.sequence,hand:scene.hand.slice(),rivers:scene.rivers.map(r=>({name:r.name,tiles:r.tiles.slice(),melds:r.melds.slice(),riichi:r.riichi})),dora:scene.dora.slice(),scores:scene.scores.map(s=>({name:s.name,points:s.points})),round:scene.round,honba:scene.honba,kyotaku:scene.kyotaku,remaining:scene.remaining,selfMelds:scene.selfMelds.slice(),legal:row.coreLegal.slice(),q:e.q.slice(),recommended:e.recommended,attempts:0,streak:0,due:now};
}
export function dueCards(deck,now=Date.now()){return deck.filter(c=>c.due<=now).sort((a,b)=>a.due-b.due||a.id.localeCompare(b.id));}
export function answerCard(card,action,now=Date.now()){
 if(!card.legal.includes(action)||!Number.isFinite(card.q[action]))throw Error('illegal drill answer');
 const gap=card.q[card.recommended]-card.q[action],matched=gap===0,streak=matched?card.streak+1:0;
 const days=matched?[1,3,7,14,30][Math.min(streak-1,4)]:0;
 return {gap,matched,card:{...card,attempts:card.attempts+1,streak,due:now+(days?days*86400000:600000)}};
}
