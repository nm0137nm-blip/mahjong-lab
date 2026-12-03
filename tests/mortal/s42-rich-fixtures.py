"""Generate legal public fictional histories with original Mortal arena.
Policy is solely a fixture generator, not S42 or a coach. Never retain hidden
opponent tiles in per-seat histories. Fixed seed, no private inputs.
"""
import gzip,json,sys
from pathlib import Path
import numpy as np
from libriichi.arena import OneVsThree
class FixturePolicy:
    engine_type='mortal';is_oracle=False;version=4
    enable_quick_eval=False;enable_rule_based_agari_guard=False
    def __init__(self,name):self.name=name
    def react_batch(self,states,masks,invisible):
        assert invisible is None
        actions=[];qs=[];ms=[]
        for x,m in zip(states,masks):
            x=np.asarray(x);m=np.asarray(m,bool)
            q=np.full(46,-1e6,dtype=np.float32)
            legal=np.flatnonzero(m)
            assert len(legal)
            if x[870,0]:
                q[legal]=0
            else:
                for a in legal:
                    if a<37:
                        t=[4,13,22][a-34] if a>=34 else a
                        q[a]=float(x[876,t])*50+float(x[875,t])*20+float(x[995,t])*10+float(x[944,t])*.01-a*.0001
                        if a>=34:q[a]-=1
                    else:q[a]={37:150,38:30,39:30,40:30,41:35,42:100,43:200,44:-10,45:0}[a]
                # Aggressive calls on roughly one third of opportunities to
                # retain both open and closed hand trajectories.
                h=int(np.sum(x[0]*np.arange(1,35)))+int(np.sum(x[835]*4))
                if h%3:
                    for a in (38,39,40,41):
                        if m[a]:q[a]=-1
            a=int(np.argmax(q));assert m[a]
            actions.append(a);qs.append(q.tolist());ms.append(m.tolist())
        return actions,qs,ms,[True]*len(actions)
def main():
    out=Path('/tmp/s42-fictional-arena');out.mkdir(exist_ok=True)
    arena=OneVsThree(disable_progress_bar=True,log_dir=str(out))
    arena.py_vs_py(FixturePolicy('fixture-a'),FixturePolicy('fixture-b'),(84173,126031),2)
    files=sorted(out.glob('*.json.gz'));assert len(files)==8
    scenes=[];counts={}
    for f in files:
        events=[json.loads(l) for l in gzip.open(f,'rt') if l.strip()]
        name=f.stem;rounds=[];current=None
        for e in events:
            e={k:v for k,v in e.items() if k!='meta'}
            t=e['type'];counts[t]=counts.get(t,0)+1
            if t=='start_kyoku':current=[e]
            elif t=='end_kyoku':
                assert current;rounds.append(current);current=None
            elif current is not None and t not in ('hora','ryukyoku'):current.append(e)
        for rid,es in enumerate(rounds):
            for seat in range(4):
                masked=[{'type':'start_game','names':['A','B','C','D']}]
                for e in es:
                    e=dict(e)
                    if e['type']=='start_kyoku':e['tehais']=[h if p==seat else ['?']*13 for p,h in enumerate(e['tehais'])]
                    if e['type']=='tsumo' and e['actor']!=seat:e['pai']='?'
                    masked.append(e)
                scenes.append({'name':f'{name}-{rid}-seat{seat}','seat':seat,'events':masked})
    assert len(scenes)>32 and counts.get('dahai',0)>100
    Path(sys.argv[1]).write_text(json.dumps(scenes))
    print('S42_RICH_FIXTURE_EVENTS '+json.dumps({'matches':len(files),'seat_rounds':len(scenes),'event_counts':counts}),flush=True)
if __name__=='__main__':main()
