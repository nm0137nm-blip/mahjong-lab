// Reference learning only: group by choice context and source version, never mix scores.
import {decisionContext,validatedDecision} from './match-policy.mjs?v=8';
// Personal practice deck; never contributes to formal measurements.
export function makeCard(matchId,row,scene,now=Date.now(),source=null){
 const e=row?.evaluation;if(e?.status!=='ok'||row.coreLegal.length<2||!scene||!Array.isArray(scene.hand)||!row.legalChoices||!scene.rivers?.every(r=>Array.isArray(r.discards)))return null;
 // copy only the existing explicitly visible scene, never the game model
 return {schema:3,id:matchId+':'+row.sequence,context:decisionContext(row),source:source?JSON.parse(JSON.stringify(source)):null,originalGap:e.gap,misses:0,lastGap:null,hand:scene.hand.slice(),drawn:scene.drawn??null,ownWind:scene.ownWind,ownSeat:scene.ownSeat,activeSeat:scene.activeSeat,latestDiscard:scene.latestDiscard?{seat:scene.latestDiscard.seat,tile:scene.latestDiscard.tile}:null,choices:JSON.parse(JSON.stringify(row.legalChoices)),rivers:scene.rivers.map(r=>({name:r.name,wind:r.wind,tiles:r.tiles.slice(),discards:r.discards.map(d=>({tile:d.tile,tsumogiri:d.tsumogiri,riichi:d.riichi,called:d.called})),melds:r.melds.slice(),riichi:r.riichi})),dora:scene.dora.slice(),scores:scene.scores.map(s=>({name:s.name,wind:s.wind,points:s.points,rank:s.rank})),round:scene.round,honba:scene.honba,kyotaku:scene.kyotaku,remaining:scene.remaining,selfMelds:scene.selfMelds.slice(),legal:row.coreLegal.slice(),q:e.q.slice(),recommended:e.recommended,attempts:0,streak:0,due:now};
}
const supported=c=>c?.schema===2||c?.schema===3;
const contextOf=c=>c.context||decisionContext({type:c.choices?.phase==='reaction'?'call':'discard',coreLegal:c.legal});
export function dueCards(deck,now=Date.now()){return deck.filter(c=>supported(c)&&Number.isFinite(c.due)&&c.due<=now).sort((a,b)=>Number((b.misses||0)>0)-Number((a.misses||0)>0)||a.due-b.due||a.id.localeCompare(b.id));}
export function practiceSummary(deck,now=Date.now()){
 const groups=new Map();let excluded=0;
 for(const c of deck){if(!supported(c)||!Array.isArray(c.legal)||!Number.isFinite(c.due)){excluded++;continue;}const context=contextOf(c),key=JSON.stringify([c.source??null,context]);
 if(!groups.has(key))groups.set(key,{context,source:c.source??null,cards:0,due:0,attemptedCards:0,attempts:0,knownMisses:0,legacyAttempts:0});const g=groups.get(key);g.cards++;g.due+=Number(c.due<=now);g.attemptedCards+=Number(c.attempts>0);g.attempts+=Number.isInteger(c.attempts)&&c.attempts>=0?c.attempts:0;if(Number.isInteger(c.misses)&&c.misses>=0)g.knownMisses+=c.misses;else g.legacyAttempts+=c.attempts||0;}
 return {groups:[...groups.values()],excluded};
}
export function answerCard(card,action,now=Date.now()){
 const checked=validatedDecision({coreLegal:card.legal,chosen:action,op:{best:card.recommended,qLegal:card.q}});if(checked.status!=='ok')throw Error('illegal or invalid drill answer');
 const gap=checked.gap,matched=gap===0,streak=matched?card.streak+1:0;
 const days=matched?[1,3,7,14,30][Math.min(streak-1,4)]:0;
 return {gap,matched,card:{...card,attempts:card.attempts+1,...(card.schema===3?{misses:(card.misses||0)+Number(!matched),lastGap:gap}:{}),streak,due:now+(days?days*86400000:600000)}};
}
