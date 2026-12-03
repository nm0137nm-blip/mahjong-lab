"""Fixed-action gap explanation with coherent MJAI endpoint factorial comparisons.
No interpolated or mixed encoder inputs. The reference gap is explicitly retained.
Score and round changes are made by original event fixtures, including any
derived encoder consequences. The interaction is a finite difference, not allocated."""
import importlib.util,json,sys
from pathlib import Path
import numpy as np
p=Path(__file__).with_name('s42-frozen-circuit.py')
spec=importlib.util.spec_from_file_location('frozen',p);f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
def decompose(g):
    a,b,c,d=g
    return np.array([a,b-a,c-a,d-b-c+a])
def main():
    brain,head=f.load()
    scenes=json.loads(Path(sys.argv[1]).read_text())
    names,data,parity=f.test_replay(brain,head,scenes)
    registry=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows']
    groups={}
    for r in registry:groups.setdefault(r['group'],[]).append(r['channel'])
    scores=['25000-25000-25000-25000','31000-21000-31000-17000','42000-12000-26000-20000']
    rows=[]
    for rd in range(4):
        for seat in range(4):
            for si in (1,2):
                keys=[f'round-{wind}-{rd}-seat-{seat}-scores-{scores[s]}' for wind,s in [(0,0),(0,si),(1,0),(1,si)]]
                x,m,q=zip(*(data[k] for k in keys))
                f.require(all(np.array_equal(x[0][0,:7].numpy(),v[0,:7].numpy()) for v in x),'fixed own hand and red tiles')
                common=np.logical_and.reduce(m)
                f.require(common.sum()>=2,'common actions')
                target=np.flatnonzero(m[-1]);top=target[np.argsort(q[-1][target],kind='stable')[-2:][::-1]]
                a,b=map(int,top)
                # Do not silently switch to other actions: report an ineligible
                # target explicitly if the actual top two are not both common.
                if not (common[a] and common[b]):
                    rows.append({'round':rd,'seat':seat,'score_variant':si,'eligible':False,'reason':'target top two not common'})
                    continue
                g=np.array([float(v[a])-float(v[b]) for v in q])
                terms=decompose(g);f.require(abs(terms.sum()-g[-1])<=1e-10,'exact factorial closure')
                reverse_anchor=decompose(g[[3,2,1,0]])
                f.require(abs(reverse_anchor.sum()-g[0])<=1e-10,'reverse closure')
                # Compare score effect at East and South instead of attributing
                # their interaction to either variable.
                changed={}
                for label,i,j in [('score_east',0,1),('score_south',2,3),('round_even',0,2),('round_uneven',1,3)]:
                    nz=(x[i]!=x[j]).any(-1)[0].numpy()
                    changed[label]={k:int(nz[idx].sum()) for k,idx in groups.items() if nz[idx].any()}
                row={'round':rd,'seat':seat,'score_variant':si,'eligible':True,'fixed_actions':[a,b],'target_gap':float(g[-1]),'gaps_E0_E1_S0_S1':g.tolist(),'reference_gap':float(terms[0]),'score_effect_at_east':float(terms[1]),'round_effect_at_even_score':float(terms[2]),'interaction':float(terms[3]),'score_effect_at_south':float(g[3]-g[2]),'round_effect_at_uneven_score':float(g[3]-g[1]),'reverse_reference_terms':reverse_anchor.tolist(),'changed_encoder_groups':changed,'mask_equal':bool(all(np.array_equal(m[0],v) for v in m))}
                rows.append(row)
                print('S42_LEGAL_FACTORIAL_PAIR '+json.dumps(row,allow_nan=False),flush=True)
    eligible=[r for r in rows if r['eligible']]
    f.require(len(rows)==32 and len(eligible)>0,'factorial coverage')
    report={'schema':'s42-legal-factorial-fictional-v1','scope':'32 factorial contrasts on 96 original synthetic initial-turn event fixtures; comparisons share hand, seat and kyoku number; score and round wind varied. All inputs encoded by actual WASM/native event states; no hybrid/interpolated tensors. Fixed target top-two legal action gap, only compared when common to all four corners. Main effects are relative to East/equal-score reference, interaction kept explicit. Reference gap remains unexplained; not a general importance or causal claim. Repeated corners are not independent samples.','parity':parity,'rows':rows,'eligible':len(eligible),'attempted':len(rows)}
    Path('s42-legal-factorial-report.json').write_text(json.dumps(report,allow_nan=False,indent=2))
    print('S42_LEGAL_FACTORIAL_COMPLETE '+json.dumps({'eligible':len(eligible),'attempted':len(rows),'max_closure':max(abs(r['reference_gap']+r['score_effect_at_east']+r['round_effect_at_even_score']+r['interaction']-r['target_gap']) for r in eligible),'mean_abs_interaction':float(np.mean([abs(r['interaction']) for r in eligible]))}),flush=True)
if __name__=='__main__':main()
