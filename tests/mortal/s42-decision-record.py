"""Read-only audit of the existing integrated trace artifact.
Build a human-readable decision record from actual values, not a new
attribution scheme. No replay, private data, or trained approximation.
"""
import hashlib,io,json,sys,zipfile,math
from pathlib import Path
import numpy as np
SHA='ba92360960f0b1af778326dfd7939be89579aa5a2831f92de961ff7d015f860b'
TILES=[f'{i}{s}' for s in 'mps' for i in range(1,10)]+list('ESWNPFC')+['5mr','5pr','5sr']
ACT=TILES+['reach','chi_low','chi_mid','chi_high','pon','kan','agari','ryukyoku','pass']
def tile(t):return TILES[t] if isinstance(t,int) else t
def deaka(t):return [4,13,22][t-34] if 34<=t<=36 else t
def hand(s):
    out=[]
    for t,n in enumerate(s['tehai']):
        a=[TILES[t]]*n
        if t in (4,13,22) and s['akas_in_hand'][t//9]:
            assert a;a[-1]=TILES[t]+'r'
        out+=a
    return out
def main(path):
    raw=Path(path).read_bytes();assert hashlib.sha256(raw).hexdigest()==SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert len(z.namelist())==3 and len(set(z.namelist()))==3
        rep=json.loads(z.read('s42-integrated-report.json'))
        enc=json.loads(z.read('s42-rich-encoder-report.json'))
        arr=np.load(io.BytesIO(z.read('s42-integrated-example.npz')),allow_pickle=False)
    assert rep['decisions']==enc['decisions']==1679 and rep['legal_q']==12837
    assert enc['raw_pass']==enc['encoder_pass']==1679 and not enc['errors']
    assert rep['max_ulp']==1 and not any(rep['argmax_disagreements'].values())
    assert len(rep['examples'])==6
    registry=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows']
    assert [r['channel'] for r in registry]==list(range(1012))
    rows=[];values=None;root_audit={}
    for k,e in enumerate(rep['examples']):
        g=e['graph'];nodes=e['nodes'];s=e['state'];a,b=g['actions'];root=g['roots'];actual=g['actual']
        seen=set();todo=list(root.values())
        while todo:
            i=todo.pop()
            if i in seen:continue
            seen.add(i);node=nodes[i]
            assert node['id']==i and all(0<=j<i for j in node['parents'])
            todo+=node['parents']
        assert seen==set(range(len(nodes))) and len(nodes)==1105
        assert abs(actual['top_Q']-actual['runnerup_Q']-actual['top_gap'])<=1e-12
        qrows=[]
        for label,action in [('top_Q',a),('runnerup_Q',b)]:
            cands=[c for c in (e['sp_output'] or []) if action<37 and c['tile']==action]
            # SP candidate table may not contain the action (e.g. calls,
            # shanten-worsening discards). Never invent a missing EV.
            cand=cands[0] if len(cands)==1 else None
            qrows.append({'action':ACT[action],'action_id':action,'q':actual[label],
                'centered_advantage':actual[label]-actual['V'],
                'sp_candidate':None if cand is None else {'shanten_down':cand['shanten_down'],'required':[[tile(t),n] for t,n in cand['required']],
                    'required_count':cand['num_required_tiles'],
                    'tenpai_probability':cand['tenpai'][0] if cand['tenpai'] else None,
                    'win_probability':cand['win'][0] if cand['win'] else None,
                    'expected_points':cand['ev'][0] if cand['ev'] else None}})
        row={'scene':e['scene'],'index':e['index'],'seat':s['player_id'],'round':{'wind':tile(s['bakaze']),'number':s['kyoku_zero_based']+1,'honba':s['honba'],'kyotaku':s['kyotaku']},
            'relative_scores':s['scores_relative'],'rank':s['rank_zero_based']+1,'own_turn':s['turn'],'tiles_left':s['tiles_left'],
            'hand':hand(s),'shanten_state':s['shanten'],'shanten_current':s['real_time_shanten'],'dora_indicators':[tile(t) for t in s['dora_indicators']],
            'rivers':[[tile(t) for t in a] for a in s['kawa_overview']],
            'melds':[[[tile(t) for t in m] for m in a] for a in s['fuuro']],
            'closed_kans':[[tile(t) for t in a] for a in s['ankan']],
            'riichi':s['riichi_accepted'],'furiten':s['furiten'],'V':actual['V'],'actions':qrows,'gap':actual['top_gap'],
            'source_events':e['events'],'graph_node_count':len(nodes),'roots':root,
            'note':'SP quantities are actual model inputs, not proven contributions to Q. Q and V are model evaluation units, not points.'}
        if k==0:
            assert set(arr.files)=={str(i) for i in range(len(nodes))}
            val=[arr[str(i)] for i in range(len(nodes))]
            assert all(list(x.shape)==nodes[i]['shape'] and np.isfinite(x).all() for i,x in enumerate(val))
            for name,i in root.items():assert abs(float(val[i][0,0])-actual[name])<=1e-12
            vnode=nodes[root['V']]
            rawhead=vnode['parents'][0];logits=val[rawhead][0]
            assert logits.shape==(47,) and nodes[rawhead]['op']=='linear'
            qnode=nodes[root['top_Q']];assert qnode['op']=='subtract'
            meanid=qnode['parents'][1];mn=nodes[meanid];assert mn['op']=='legal_adv_mean'
            legal=mn['attrs']['legal'];mean=math.fsum(float(logits[i+1]) for i in legal)/len(legal)
            assert abs(mean-float(val[meanid][0,0]))<=1e-12
            for qr in qrows:
                i=qr['action_id'];qr['raw_advantage']=float(logits[i+1])
                assert abs(qr['q']-(float(logits[0])+qr['raw_advantage']-mean))<=1e-12
            row['legal_advantage_mean']=mean;row['legal_actions']=[ACT[i] for i in legal]
            row['head_formula']='Q(a)=V+A(a)-mean(A over legal actions)'
            row['gap_formula']='Q(a)-Q(b)=A(a)-A(b)'
            row['head_linear_node']=nodes[rawhead];row['latent_node']=nodes[nodes[rawhead]['parents'][0]]
            # Independently inspect actual stored nodes and preserve both
            # factors of all products, not a chosen share of influence.
            errors=[];counts={}
            for i,n in enumerate(nodes):
                op=n['op'];p=n['parents'];at=n['attrs'];v=val[i];expected=None
                if op=='multiply':expected=val[p[0]]*val[p[1]]
                elif op=='add':expected=val[p[0]]+val[p[1]]
                elif op=='subtract':expected=val[p[0]]-val[p[1]]
                elif op=='mean_last':expected=val[p[0]].mean(-1)
                elif op=='max_last':expected=val[p[0]].max(-1)
                elif op=='unsqueeze_last':expected=val[p[0]][...,None]
                elif op=='flatten':expected=val[p[0]].reshape(v.shape)
                elif op=='select':expected=val[p[0]][:,at['column']:at['column']+1]
                if expected is not None:
                    err=float(np.max(np.abs(expected-v)));assert err<=1e-10,(i,op,err)
                    errors.append(err);counts[op]=counts.get(op,0)+1
            input_arr=val[0][0];assert input_arr.shape==(1012,34)
            groups={}
            for r in registry:
                i=r['channel'];group=r['group'];groups.setdefault(group,{'channels':0,'nonzero_channels':0,'nonzero_cells':0})
                t=groups[group];t['channels']+=1;t['nonzero_channels']+=int(np.any(input_arr[i]!=0));t['nonzero_cells']+=int(np.count_nonzero(input_arr[i]))
            row['encoded_input_groups']=groups
            root_audit={'checked_nodes':sum(counts.values()),'operator_counts':counts,'max_error':max(errors),'head_formula_error':max(abs(q['q']-(row['V']+q['raw_advantage']-mean)) for q in qrows)}
        rows.append(row)
        compact={k:v for k,v in row.items() if k not in ('source_events','rivers','encoded_input_groups','head_linear_node','latent_node','roots')}
        print('S42_DECISION_RECORD '+json.dumps(compact,ensure_ascii=False,allow_nan=False),flush=True)
    result={'schema':'s42-actual-decision-record-v1','scope':'Read existing integrated artifact, verify byte hash, actual Q arithmetic and saved graph structure; six fictional decisions. No unique causal attribution or independently verified all encoder predicates. Only first case has saved complete tensor values. SP table values are inputs, not explanations of why a model favors a candidate.','source_sha256':SHA,'records':rows,'stored_graph_audit':root_audit}
    Path('s42-decision-records.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2))
    print('S42_DECISION_RECORD_COMPLETE '+json.dumps({'cases':len(rows),'artifact_sha_verified':True,'stored_graph_audit':root_audit}),flush=True)
if __name__=='__main__':main(sys.argv[1])
