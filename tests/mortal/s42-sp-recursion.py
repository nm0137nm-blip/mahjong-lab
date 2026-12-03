"""Trace the original single-player DP recurrence on bounded fictional cases.
Record actual state/child operands, not a fitted probability or new policy.
Pinned Rust computation remains unchanged; Python independently checks the
recorded recurrence and connects child nodes to their original results.
"""
import json,os,subprocess,sys,base64
from pathlib import Path
import numpy as np
ROOT=Path(os.environ.get('MORTAL_SOURCE','/tmp/Mortal'))
KEY=r'''fn s42_trace_state(s: &State) -> serde_json::Value {
    serde_json::json!({"hand":s.tehai.to_vec(),"red":s.akas_in_hand,
        "wall":s.tiles_in_wall.to_vec(),"red_wall":s.akas_in_wall,
        "extra":s.n_extra_tsumo})
}
'''
def replace_once(s,a,b):
    assert s.count(a)==1,(a[:100],s.count(a))
    return s.replace(a,b)
def patch():
    p=ROOT/'libriichi/src/algo/sp/calc.rs'
    assert subprocess.check_output(['git','hash-object',str(p)],text=True).strip()=='e3733ca5d873fc467843ba717e36852a19f8a8cf'
    s=p.read_text()
    s=replace_once(s,'const SHANTEN_THRES: i8 = 3;',KEY+'\nconst SHANTEN_THRES: i8 = 3;')
    start=s.index('    fn draw_without_tegawari_slow(');end=s.index('    fn discard(',start)
    a=s[start:end]
    a=replace_once(a,'        let mut tenpai_probs', '        let mut trace_branches = Vec::new();\n        let mut tenpai_probs')
    a=replace_once(a,'            self.state.undo_deal(tile);\n\n            let tsumo_probs', '''            let trace_child = s42_trace_state(&self.state);
            self.state.undo_deal(tile);
            trace_branches.push(match &scores_or_values {
                ScoresOrValues::Scores(scores) => serde_json::json!({"tile":tile.as_usize(),"count":count,"child":trace_child,"scores":scores}),
                ScoresOrValues::Values(_) => serde_json::json!({"tile":tile.as_usize(),"count":count,"child":trace_child})
            });
            let tsumo_probs''')
    a=replace_once(a,'        self.draw_cache[shanten as usize].insert', '''        eprintln!("S42_DP {}", serde_json::json!({"kind":"draw","shanten":shanten,
            "state":s42_trace_state(&self.state),"required_total":sum_required_tiles,
            "not_probs":not_tsumo_probs.to_vec(),"prob_table":self.tsumo_prob_table.iter().map(|r|r.to_vec()).collect::<Vec<_>>(),
            "assume_riichi":self.sup.is_menzen && self.sup.prefer_riichi,
            "double":self.sup.calc_double_riichi,"haitei":self.sup.calc_haitei,
            "branches":trace_branches,"tenpai":values.tenpai_probs.to_vec(),
            "win":values.win_probs.to_vec(),"ev":values.exp_values.to_vec()}));
        self.draw_cache[shanten as usize].insert''')
    s=s[:start]+a+s[end:]
    start=s.index('    fn discard_slow(');end=s.index('    /// None: no yaku',start)
    a=s[start:end]
    a=replace_once(a,'        let mut max_tenpai_probs','        let mut trace_branches = Vec::new();\n        let mut max_tenpai_probs')
    a=replace_once(a,'            let values;','            let values;\n            let trace_child;\n            let trace_shanten;')
    a=replace_once(a,'                values = self.draw(shanten);','                trace_child = s42_trace_state(&self.state);\n                trace_shanten = shanten;\n                values = self.draw(shanten);')
    a=replace_once(a,'                values = self.draw(shanten + 1);','                trace_child = s42_trace_state(&self.state);\n                trace_shanten = shanten + 1;\n                values = self.draw(shanten + 1);')
    a=replace_once(a,'            for i in 0..MAX_TSUMO {','            trace_branches.push(serde_json::json!({"tile":tile.as_usize(),"child":trace_child,"shanten":trace_shanten}));\n            for i in 0..MAX_TSUMO {')
    a=replace_once(a,'        self.discard_cache[shanten as usize].insert','''        eprintln!("S42_DP {}", serde_json::json!({"kind":"discard","shanten":shanten,
            "state":s42_trace_state(&self.state),"branches":trace_branches,
            "selected":max_tiles.iter().map(|t|t.as_usize()).collect::<Vec<_>>(),
            "maximize_win_prob":self.sup.maximize_win_prob,
            "tenpai":values.tenpai_probs.to_vec(),"win":values.win_probs.to_vec(),"ev":values.exp_values.to_vec()}));
        self.discard_cache[shanten as usize].insert''')
    s=s[:start]+a+s[end:]
    # Trace the score boundary, preserving the actual agari evaluator output.
    s=replace_once(s,'        Some(scores)\n    }','''        eprintln!("S42_SCORE {}", serde_json::json!({"state":s42_trace_state(&self.state),
            "win_tile":win_tile.as_usize(),"fu":fu,"han":han,"num_doras":num_doras,
            "is_oya":is_oya,"scores":scores,"additional_yakus":additional_yakus}));
        Some(scores)
    }''')
    p.write_text(s)
def replay(path):
    from libriichi.state import PlayerState
    rows=[]
    cases=json.loads(Path(path).read_text())
    for name in ('riichi-tenpai','sp-one-shanten'):
        case=next(c for c in cases if c['name']==name)
        st=PlayerState(case['seat']);expected={d['eventIndex']:d for d in case['decisions']}
        print('S42_DP_CASE '+name,file=sys.stderr,flush=True)
        for i,e in enumerate(case['events']):
            a=st.update(json.dumps(e));assert bool(a.can_act)==(i in expected)
            if not a.can_act:continue
            o,m=st.encode_obs(4,False);o=np.asarray(o,np.float32);m=np.asarray(m,bool)
            raw=base64.b64decode(expected[i]['raw'])
            assert np.array_equal(o,np.frombuffer(raw[:1012*34*4],'<f4').reshape(1012,34))
            assert np.array_equal(m,np.frombuffer(raw[1012*34*4:],np.uint8).astype(bool))
            rows.append({'name':name,'obs':o[889:].tolist(),'shanten':int(st.shanten),'events':case['events'][:i+1]})
    Path('/tmp/s42-dp-replay.json').write_text(json.dumps(rows))
def key(kind,shanten,state):
    return kind,shanten,json.dumps(state,sort_keys=True,separators=(',',':'))
def verify(path):
    p=subprocess.run([sys.executable,__file__,'replay',path],capture_output=True,text=True)
    if p.returncode:raise RuntimeError(p.stderr[-3000:])
    cases={}
    for line in p.stderr.splitlines():
        if line.startswith('S42_DP_CASE '):cases[line[12:]]={'nodes':[],'scores':[],'sp':None,'sp_input':None}
        elif line.startswith('S42_DP '):list(cases.values())[-1]['nodes'].append(json.loads(line[7:]))
        elif line.startswith('S42_SCORE '):list(cases.values())[-1]['scores'].append(json.loads(line[10:]))
        elif line.startswith('S42_SP_OUTPUT '):list(cases.values())[-1]['sp']=json.loads(line[14:])
        elif line.startswith('S42_SP_INPUT '):list(cases.values())[-1]['sp_input']=json.loads(line[13:])
    F=np.float32
    def arr(node):return np.array([node['tenpai'],node['win'],node['ev']],dtype=F)
    report=[]
    for row in json.loads(Path('/tmp/s42-dp-replay.json').read_text()):
        c=cases[row['name']];nodes={};score_map={(json.dumps(s['state'],sort_keys=True),s['win_tile']):s for s in c['scores']}
        worst=0.;links=0;terminals=0;score_links=0;root_links=0
        for n in c['nodes']:
            k=key(n['kind'],n['shanten'],n['state']);assert k not in nodes
            actual=arr(n);T=actual.shape[1];out=np.zeros_like(actual)
            if n['kind']=='draw':
                # The original probability tables use initial unseen tile count,
                # not the descendant's wall count. Reconstruct their recurrence.
                total=sum(4-v for v in c['sp_input']['tiles_seen'])
                pt=np.array(n['prob_table'],dtype=F)
                for j in range(T):
                    for i in range(4):assert abs(float(pt[i,j])-float(F(i+1)/F(total-j)))<=1e-7
                miss=np.zeros(T,dtype=F);miss[0]=1
                for j in range(min(T-1,total-n['required_total'])):
                    miss[j+1]=F(F(miss[j]*F(total-n['required_total']-j))/F(total-j))
                assert np.array_equal(miss,np.array(n['not_probs'],dtype=F))
                for b in n['branches']:
                    if 'scores' in b:
                        terminals+=1
                        sk=(json.dumps(b['child'],sort_keys=True),b['tile'])
                        if sk in score_map:
                            assert b['scores']==score_map[sk]['scores'];score_links+=1
                    else:
                        child=nodes[key('discard',n['shanten']-1,b['child'])];links+=1
                    for i in range(T):
                        if miss[i]==0:break
                        for j in range(i,T):
                            if miss[j]==0:break
                            prob=F(F(pt[b['count']-1,j]*miss[j])/miss[i])
                            if 'scores' in b:
                                bonus=int(n['assume_riichi'] and n['double'] and i==0)+int(n['assume_riichi'] and j==i)+int(n['haitei'] and j==T-1)
                                out[1,i]+=prob;out[2,i]+=F(prob*F(b['scores'][bonus]))
                            else:
                                if n['shanten']==1:out[0,i]+=prob
                                if j<T-1:
                                    if n['shanten']>1:out[0,i]+=F(prob*child[0,j+1])
                                    out[1,i]+=F(prob*child[1,j+1]);out[2,i]+=F(prob*child[2,j+1])
            else:
                values={b['tile']:nodes[key('draw',b['shanten'],b['child'])] for b in n['branches']};links+=len(n['branches'])
                for i,t in enumerate(n['selected']):
                    if t not in values:raise AssertionError('missing selected child')
                    out[:,i]=values[t][:,i]
                    def metric(v):return int(F(v[1,i]*F(1e5))) if n['maximize_win_prob'] else int(v[2,i])
                    assert metric(values[t])==max(metric(v) for v in values.values())
                # Tie selection follows the original tile priority, not audited independently here.
            err=float(np.max(np.abs(actual-out)));worst=max(worst,err)
            assert np.allclose(actual,out,rtol=2e-6,atol=2e-5),(n['kind'],n['shanten'],err)
            nodes[k]=actual
        inp=c['sp_input'];assert inp and c['sp'] and inp['cur_shanten'] in (0,1)
        init={'hand':inp['tehai'],'red':inp['akas_in_hand'],'wall':[4-v for v in inp['tiles_seen']],'red_wall':[not v for v in inp['akas_seen']],'extra':0}
        for cand in c['sp']:
            state=json.loads(json.dumps(init))
            if inp['can_discard']:
                t=cand['tile'];state['hand'][cand['deaka']]-=1
                if t in (34,35,36):state['red'][t-34]=False
            val=nodes[key('draw',inp['cur_shanten'],state)].copy();root_links+=1
            if inp['cur_shanten']==0:val[0]=1
            val[:2]=np.clip(val[:2],0,1);val[2]=np.maximum(val[2],0)
            assert np.allclose(val,arr(cand),rtol=2e-6,atol=2e-5)
        assert root_links and terminals and score_links
        report.append({'scene':row['name'],'shanten':inp['cur_shanten'],'nodes':len(nodes),'child_links':links,'root_links':root_links,'terminal_branches':terminals,'score_links':score_links,'max_recurrence_error':worst,'events':row['events'],'trace':c})
        print('S42_DP_AUDIT '+json.dumps({k:v for k,v in report[-1].items() if k not in ('events','trace')}),flush=True)
    assert len(report)==2 and {r['shanten'] for r in report}=={0,1}
    Path('s42-sp-recursion-report.json').write_text(json.dumps({'scope':'Two fictional observable event histories, 0/1-shanten; actual draw/discard recurrence and root candidate connectivity, terminal agari score boundary only. Tie priority, full yaku/fu scoring and shanten algorithms not independently decomposed yet. No private data.','rows':report},allow_nan=False))
    print('S42_DP_COMPLETE '+json.dumps({'scenes':len(report),'nodes':sum(r['nodes'] for r in report),'child_links':sum(r['child_links'] for r in report),'max_error':max(r['max_recurrence_error'] for r in report)}),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='patch':patch()
    elif sys.argv[1]=='replay':replay(sys.argv[2])
    else:verify(sys.argv[2])
