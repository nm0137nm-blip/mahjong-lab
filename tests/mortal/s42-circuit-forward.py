"""Exact group Shapley on frozen S42 synthetic encoded endpoint hybrids.
Finite forward differences telescope exactly, but hybrids are not legal states.
Compare with straight-path input gradients, not infer unique causal truth."""
import importlib.util,json,sys,math
from pathlib import Path
import numpy as np
import torch
p=Path(__file__).with_name('s42-circuit-convergence.py')
spec=importlib.util.spec_from_file_location('conv',p);conv=importlib.util.module_from_spec(spec);spec.loader.exec_module(conv)
sem=conv.sem;f=conv.f
def req(ok,msg):
    if not ok:raise AssertionError(msg)
def shapley(y,k):
    out=np.zeros((k,y.shape[1]));lo=np.full_like(out,np.inf);hi=np.full_like(out,-np.inf)
    for i in range(k):
        for s in range(1<<k):
            if s&(1<<i):continue
            d=y[s|(1<<i)]-y[s]
            out[i]+=d/(k*math.comb(k-1,s.bit_count()))
            lo[i]=np.minimum(lo[i],d);hi[i]=np.maximum(hi[i],d)
    return out,lo,hi
def main():
    # Exact interaction example: 3*4=12, each feature gets half with zero baseline.
    v,_,_=shapley(np.array([[0.],[0.],[0.],[12.]]),2);req(np.allclose(v,6),'interaction selftest')
    brain,dqn=f.load();W=dqn.net.weight.detach()
    rows=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows'];groups={}
    for r in rows:groups.setdefault(r['group'],[]).append(r['channel'])
    data=[]
    for pair in json.loads(Path(sys.argv[1]).read_text()):
        a,m0,z0,q0=sem.endpoint(pair['a'],brain,dqn);b,m1,z1,q1=sem.endpoint(pair['b'],brain,dqn)
        data.append((pair['kind'],a,b,m0,m1,z0,z1,q0,q1))
    for i,j in [(1,5),(2,6)]:
        x=data[i];y=data[j];data.append((f'compound_{i}_{j}',x[1],y[2],x[3],y[4],x[5],y[6],x[7],y[8]))
    seen=set();results=[]
    for kind,x0,x1,m0,m1,z0,z1,q0,q1 in data:
        import hashlib
        key=hashlib.sha256(x0.numpy().tobytes()+x1.numpy().tobytes()+m0.tobytes()+m1.tobytes()).hexdigest()
        req(key not in seen,'duplicate endpoints');seen.add(key)
        common=np.flatnonzero(m0&m1);req(len(common)>=2,'common actions')
        a,b=map(int,common[np.argsort(q1.numpy()[common])[-2:][::-1]])
        w=torch.stack([W[a+1]-W[b+1],W[0],W[a+1]-W[1:][torch.tensor(m1)].mean(0)])
        changed=torch.any(x0!=x1,dim=-1)[0].numpy()
        active={g:idx for g,idx in groups.items() if changed[idx].any()}
        k=len(active);req(1<=k<=10,'bounded exact subset enumeration')
        ys=[]
        for start in range(0,1<<k,16):
            batch=[]
            for s in range(start,min(start+16,1<<k)):
                x=x0.clone()
                for i,idx in enumerate(active.values()):
                    if s&(1<<i):x[:,idx]=x1[:,idx]
                batch.append(x)
            with torch.no_grad():ys.extend((brain(torch.cat(batch)).double()@w.double().T).numpy())
        y=np.asarray(ys);v,lo,hi=shapley(y,k);delta=y[-1]-y[0]
        req(np.max(np.abs(v.sum(0)-delta))<1e-10,'Shapley completeness')
        d=z1-z0;actual=np.array([float(d[a+1]-d[b+1]),float(d[0]),float(d[a+1]-d[1:][torch.tensor(m1)].mean())])
        req(np.max(np.abs(delta-actual))<=1e-4,'original Q endpoint parity')
        order=256 if kind=='concealed_tile' else 32
        ig_delta,c,latent=conv.integrate_gl(brain,x0,x1,w,order)
        ig=np.stack([c[:,idx].sum(1) for idx in active.values()])
        maskterm=float(z0[1:][torch.tensor(m0)].mean()-z0[1:][torch.tensor(m1)].mean())
        absolute=float(q1[a]-q0[a]);req(abs(delta[1]+delta[2]+maskterm-absolute)<=1e-4,'absolute Q decomposition')
        row={'kind':kind,'actions':[a,b],'active_groups':list(active),'subsets':1<<k,'target_names':['gap','V','advantage'],'actual_delta':actual.tolist(),'forward_delta':delta.tolist(),'shapley':v.tolist(),'marginal_min':lo.tolist(),'marginal_max':hi.tolist(),'ig':ig.tolist(),'ig_order':order,'ig_closure':(ig.sum(0)-ig_delta).tolist(),'method_l1_difference':np.abs(v-ig).sum(0).tolist(),'absolute_q_delta':absolute,'absolute_mask_shift':maskterm,'absolute_shapley':(v[:,1]+v[:,2]).tolist()}
        print('S42_FORWARD_PAIR '+json.dumps(row,allow_nan=False),flush=True);results.append(row)
    report={'schema':'s42-forward-shapley-fictional-v1','scope':'Nine distinct synthetic endpoint pairs. Exact enumeration of all subsets of changed encoder groups. Intermediate hybrid tensors need not be legal or consistent; group Shapley is baseline and grouping dependent, not causal. Compare with straight-path gradients; neither uniquely correct. No real data or fitting.','pairs':results}
    Path('s42-forward-report.json').write_text(json.dumps(report,allow_nan=False,indent=2))
    print('S42_FORWARD_COMPLETE '+json.dumps({'pairs':len(results),'targets':len(results)*3,'subsets':sum(r['subsets'] for r in results)}),flush=True)
if __name__=='__main__':main()
