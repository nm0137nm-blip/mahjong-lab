"""Bounded exploratory mechanistic test, not a danger predictor.
Use ORIGINAL S42 on coherent observable histories, same own hand and actual
legal mask. Decline an opponent's legal riichi, keeping the same discard.
Offset initial score/kyotaku so the two endpoints have identical current
scores and deposits. Stop before declarer's next action. A third endpoint
keeps the original initial scores (score/deposit control).
Screen existing latent units using exact head terms on discovery matches,
then test the fixed subsets on disjoint fixture seed groups.
No fitted model, no probabilities, no real/held-out production data.
Internal activation replacement is a diagnostic intervention, not a valid
game state or a change to production inference.
"""
import copy,importlib.util,json,math,sys
from pathlib import Path
import numpy as np
import torch
p=Path(__file__).with_name('s42-frozen-circuit.py')
spec=importlib.util.spec_from_file_location('frozen',p);f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
TILES=[f'{n}{s}' for s in 'mps' for n in range(1,10)]+list('ESWNPFC')
ACT=TILES+['5mr','5pr','5sr','reach','chi_low','chi_mid','chi_high','pon','kan','agari','ryukyoku','pass']
def deaka(t):return t[:2] if t in ('5mr','5pr','5sr') else t
def replay(events,seat):
    st=f.PlayerState(seat)
    for ev in events:act=st.update(json.dumps(ev))
    assert act.can_act
    x,m=st.encode_obs(4,False)
    return np.asarray(x,np.float32),np.asarray(m,bool)
def pair(sc):
    es=sc['events'];seat=sc['seat']
    for i,e in enumerate(es):
        if e['type']!='reach' or e['actor']==seat:continue
        opp=e['actor']
        # Select the first own draw after acceptance, before the declarer's
        # next draw. No intervening calls or additional riichi.
        accept=None;end=None
        for j in range(i+1,min(i+20,len(es))):
            ev=es[j];t=ev['type']
            if t=='reach_accepted' and ev['actor']==opp:accept=j
            elif t in ('chi','pon','daiminkan','ankan','kakan','reach','dora','hora','ryukyoku'):break
            elif t=='tsumo' and ev['actor']==opp:break
            elif t=='tsumo' and ev['actor']==seat and accept is not None:end=j;break
        if end is None:continue
        ep=copy.deepcopy(es[:end+1]);plain=[copy.deepcopy(v) for k,v in enumerate(ep) if k not in (i,accept)]
        matched=copy.deepcopy(plain);st=next(v for v in matched if v['type']=='start_kyoku')
        if st['scores'][opp]<2000:continue
        st['scores'][opp]-=1000;st['kyotaku']+=1
        # No hidden hand information; the original arena demonstrated legal
        # riichi. Choosing the same discard without declaration is legal.
        try:
            X1,m1=replay(ep,seat);X0,m0=replay(matched,seat);Xc,mc=replay(plain,seat)
        except Exception:continue
        if not np.array_equal(m0,m1) or not np.array_equal(mc,m1):continue
        if not np.array_equal(X0[:35],X1[:35]):continue
        if not np.array_equal(Xc[:7],X1[:7]):continue
        rel=(opp-seat)%4
        if X1[856+rel,0]!=1 or X0[856+rel,0]!=0:continue
        # Fix the comparison using public same-tile discards, not model
        # preference. "Non-genbutsu" is not necessarily a dangerous tile.
        gen={deaka(v['pai']) for v in ep if v['type']=='dahai' and v['actor']==opp}
        ids=[int(a) for a in np.flatnonzero(m1) if a<34]
        safe=[a for a in ids if TILES[a] in gen];other=[a for a in ids if TILES[a] not in gen]
        if not safe or not other:continue
        cand=[]
        for a in safe:
            for b in other:
                if not np.array_equal(X1[875:878,a],X1[875:878,b]):continue
                # Prefer matching single-player tables and visible counts,
                # but retain and report all remaining differences.
                dist=float(np.abs(X1[961:1012,a]-X1[961:1012,b]).sum())
                cand.append((dist,abs(float(X1[835,a]-X1[835,b])),a,b))
        if not cand:continue
        dist,vd,a,b=min(cand)
        # Fixture identity excludes seat/round and seat rotation suffix.
        match=sc['name'].split('.json',1)[0]
        seed='_'.join(match.split('_')[:2])
        return {'scene':sc['name'],'seed':seed,'seat':seat,'opponent':opp,'relative_opponent':rel,'actions':[a,b],
                'genbutsu':sorted(gen),'sp_column_distance':dist,'visible_count_difference':vd*4,
                'events':{'declared':ep,'declined_matched_score':matched,'declined_original_score':plain},
                'inputs':np.stack([X0,X1,Xc]),'mask':m1,
                'changed_riichi_channels':np.flatnonzero(np.any(X0!=X1,axis=1)).tolist(),
                'changed_score_control_channels':np.flatnonzero(np.any(X0!=Xc,axis=1)).tolist()}
    return None
def metric(actual,pred):
    actual=np.asarray(actual);pred=np.asarray(pred)
    den=float(np.abs(actual).sum())
    return {'n':len(actual),'sum_abs_actual':den,'mae':float(np.abs(actual-pred).mean()),'relative_l1_error':float(np.abs(actual-pred).sum()/den) if den>1e-9 else None,'sign_agreement':float(np.mean(np.sign(actual)==np.sign(pred)))}
def main(path):
    torch.set_num_threads(2)
    brain,head=f.load();brain.double();head.double()
    scenes=json.loads(Path(path).read_text());pairs=[];seen=set()
    for sc in scenes:
        r=pair(sc)
        if r is None:continue
        # one comparison per distinct round and observer; no duplicate pair
        key=r['scene']
        assert key not in seen;seen.add(key);pairs.append(r)
    seeds=sorted(set(r['seed'] for r in pairs))
    if len(seeds)<2 or len(pairs)<8:
        result={'status':'INSUFFICIENT_COHERENT_PAIRS','pairs':len(pairs),'seeds':seeds}
        Path('s42-semantic-circuit-report.json').write_text(json.dumps(result))
        print('S42_SEMANTIC_COMPLETE '+json.dumps(result),flush=True);return
    # No seed overlap. Discovery/validation is only on fictional fixtures;
    # no sealed confirmation data is used.
    train=[i for i,r in enumerate(pairs) if r['seed'] in seeds[::2]]
    test=[i for i,r in enumerate(pairs) if r['seed'] not in seeds[::2]]
    assert train and test
    W=head.net.weight.detach();B=head.net.bias.detach();terms=[];controls=[]
    vterms=[];vcontrols=[];rows=[]
    with torch.no_grad():
        for r in pairs:
            x=torch.tensor(r['inputs'],dtype=torch.float64);z=brain(x);h=head.net(z)
            direct=head(z,torch.tensor(np.broadcast_to(r['mask'],(3,46)).copy()))
            a,b=r['actions'];w=W[a+1]-W[b+1]
            delta=(z[1]-z[0])*w;ctrl=(z[2]-z[0])*w
            vd=(z[1]-z[0])*W[0];vc=(z[2]-z[0])*W[0]
            gap=h[:,a+1]-h[:,b+1]
            assert float((gap-(direct[:,a]-direct[:,b])).abs().max())<=1e-10
            assert abs(float(delta.sum()-(gap[1]-gap[0])))<=1e-10
            assert abs(float(ctrl.sum()-(gap[2]-gap[0])))<=1e-10
            assert abs(float(vd.sum()-(h[1,0]-h[0,0])))<=1e-10
            terms.append(delta.numpy());controls.append(ctrl.numpy());vterms.append(vd.numpy());vcontrols.append(vc.numpy())
            rows.append({k:v for k,v in r.items() if k not in ('inputs','mask')}|{'mask':r['mask'].tolist(),'gap_endpoints':gap.tolist(),'V_endpoints':h[:,0].tolist(),'riichi_gap_change':float(delta.sum()),'score_control_gap_change':float(ctrl.sum()),'riichi_V_change':float(vd.sum()),'score_control_V_change':float(vc.sum())})
    summaries={}
    for label,D,K in [('A_gap',np.array(terms),np.array(controls)),('V',np.array(vterms),np.array(vcontrols))]:
        # Screen original units without regression or optimization.
        # Rank by mean absolute exact original head term on discovery only.
        order=np.argsort(-np.abs(D[train]).mean(0),kind='stable')
        report=[]
        for n in (8,16,32,64,128,256,512,1024):
            ix=order[:n]
            p=D[:,ix].sum(1);actual=D.sum(1)
            c=K[:,ix].sum(1);control=K.sum(1)
            # Algebraically identical to swapping only these final activations
            # between actual endpoints, with the original head held fixed.
            report.append({'units':n,'indices':ix.tolist(),'discovery':metric(actual[train],p[train]),'validation':metric(actual[test],p[test]),'score_control_validation':metric(control[test],c[test]),'validation_selected_control_abs':float(np.abs(c[test]).sum()),'validation_selected_riichi_abs':float(np.abs(p[test]).sum())})
        summaries[label]=report
    # No positive concept label if the subset is not both compact and
    # generalizing. This pilot is not proof even if it passes the screen.
    decision={}
    for label,rs in summaries.items():
        passing=[r for r in rs if r['units']<=64 and r['validation']['relative_l1_error'] is not None and r['validation']['relative_l1_error']<=.25 and r['validation']['sign_agreement']>=.8 and r['validation_selected_control_abs']<=.25*r['validation_selected_riichi_abs']]
        decision[label]={'status':'CANDIDATE_ONLY' if passing else 'NO_COMPACT_SELECTIVE_CANDIDATE_IN_PILOT','smallest_units':passing[0]['units'] if passing else None}
    result={'scope':'Fictional matched riichi-declined endpoints, identical current score/rank/round/own hand/dora/legal mask. Final latent unit head terms only; no explicit danger probability, no unique semantic attribution. Score/deposit control is not a pure single-variable control. Same-discard no-riichi alternative uses public information; unseen opponent hands not provided to S42. Results exploratory; selection and validation grouped by fixture seed, not independent production test.','pairs':len(pairs),'discovery_count':len(train),'validation_count':len(test),'discovery_seeds':seeds[::2],'validation_seeds':[s for s in seeds if s not in seeds[::2]],'rows':rows,'summaries':summaries,'decision':decision}
    Path('s42-semantic-circuit-report.json').write_text(json.dumps(result,allow_nan=False))
    print('S42_SEMANTIC_COMPLETE '+json.dumps({k:result[k] for k in ('pairs','discovery_count','validation_count','discovery_seeds','validation_seeds','decision')}|{'metrics':{k:[{a:b for a,b in x.items() if a!='indices'} for x in rs] for k,rs in summaries.items()}},allow_nan=False),flush=True)
if __name__=='__main__':main(sys.argv[1])
