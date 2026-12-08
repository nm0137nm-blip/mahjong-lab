// Deterministic explanation from pre-decision facts only. No model rationale or
// counterfactual inferred from observed correlations.
import {discardTile} from './match-policy.mjs?v=8';
const finite=x=>typeof x==='number'&&Number.isFinite(x);
const tile=p=>typeof p==='string'?p.slice(0,2):null;
export function explainDecision(entry){
 const row=entry?.practical,e=row?.evaluation,view=entry?.scene;
 const facts=[],model=[],principles=[];
 const candidates=(entry?.candidates||[]).filter(c=>tile(c.p)&&finite(c.shanten)&&finite(c.ukeire));
 const own=candidates.find(c=>c.p===entry.discard)||candidates.find(c=>tile(c.p)===tile(entry?.discard));
 const best=e?.status==='ok'?discardTile(e.recommended):null;
 const alt=best?candidates.find(c=>tile(c.p)===best):null;
 if(view){
  if(finite(view.remaining))facts.push('残り牌数：'+view.remaining+'枚。');
  const riichi=(view.rivers||[]).filter((r,i)=>i!==view.ownSeat&&r.riichi===true);
  if(riichi.length)facts.push('他家の立直：'+riichi.map(r=>r.wind||r.name).join('、')+'。');
 }
 if(entry?.type==='discard'){
  if(own&&alt){
   facts.push('自分の打牌後：'+own.shanten+'向聴・受け入れ'+own.ukeire+'枚。S42の打牌後：'+alt.shanten+'向聴・受け入れ'+alt.ukeire+'枚。');
   if(own.shanten!==alt.shanten)facts.push('向聴数の差：自分－S42 = '+(own.shanten-alt.shanten)+'。');
   else facts.push('向聴数は同じ。受け入れの差：自分－S42 = '+(own.ukeire-alt.ukeire)+'枚。');
  }else facts.push('比較できる打牌後の牌効率は一部未取得。推測で補いません。');
  principles.push('一般に、向聴数と直接受け入れは速度の比較材料です。打点・良形変化・守備・着順は別に検討します。受け入れは見かけ上の残枚数で、実際の山の枚数ではありません。');
 }else if(row?.legalChoices?.phase==='reaction'){
  facts.push('合法な鳴き・和了・見送りのカテゴリ数：'+(row.coreLegal?.length??0)+'。');
  principles.push('一般に、副露は速度と引き換えに手役・打点・守備の選択肢を変えます。鳴くこと自体を常に有利または不利とは判定しません。');
 }else if(row?.legalChoices?.phase==='turn'){
  principles.push('一般に、和了・立直・カン・途中流局は打牌効率と異なる行動です。合法な行動同士の比較が必要です。');
 }
 if(e?.status==='ok'&&finite(e.gap)){
  model.push('選択順位：'+e.rank+'。同一局面のΔQ：'+e.gap.toFixed(5)+'。');
  model.push(e.chosen===e.recommended?'S42の最上位行動と一致。':e.gap===0?'S42の最上位と同値。':'S42の最上位行動と不一致。');
 }else model.push('評価未取得または不一致。推奨や重要度は判定しません。');
 if((view?.rivers||[]).some((r,i)=>i!==view.ownSeat&&r.riichi===true))principles.push('他家立直がある場合、押し引きには自分の手牌価値・進行度・現物などの安全情報・点数状況を併せて考えます。ここでは放銃率を推定していません。');
 return {facts,model,principles,reason:'S42がこの評価を出した理由は未特定です。事実の差だけで因果関係を断定しません。'};
}
