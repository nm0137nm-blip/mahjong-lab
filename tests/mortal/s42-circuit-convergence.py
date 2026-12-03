"""Convergence audit of frozen S42 input attribution. No private data or fitting.
Gauss-Legendre integration of true input gradients, exact linear latent endpoint
contribution, and independent refinement stability. No residual redistribution."""
import importlib.util,json,sys
from pathlib import Path
import numpy as np
import torch
p=Path(__file__).with_name('s42-source-channel-attribution.py')
spec=importlib.util.spec_from_file_location('semantic',p);sem=importlib.util.module_from_spec(spec);spec.loader.exec_module(sem)
f=sem.f
def integrate_gl(brain,x0,x1,w,order):
    nodes,weights=np.polynomial.legendre.leggauss(order)
    dx=(x1-x0).detach()
    accum=torch.zeros((len(w),*x0.shape),dtype=torch.float64)
    for node,weight in zip(nodes,weights):
        x=(x0+dx*float((node+1)/2)).detach().requires_grad_(True)
        h=f.replay(brain,x);targets=(h@w.T)[0]
        for i,y in enumerate(targets):
            g=torch.autograd.grad(y,x,retain_graph=i+1<len(w))[0]
            accum[i]+=g.detach().double()*float(weight/2)
    with torch.no_grad():
        h0=f.replay(brain,x0);h1=f.replay(brain,x1)
        latent=(h1-h0).double()*w.double()
        delta=(h1.double()@w.double().T-h0.double()@w.double().T)[0]
    result=accum*dx.double()
    return delta.numpy(),result[:,0].sum(-1).numpy(),latent.sum(-1).numpy()
def audit(brain,x0,x1,w,groups,orders=(16,32,64,128,256)):
    prev=None;records=[]
    for order in orders:
        delta,c,latent=integrate_gl(brain,x0,x1,w,order)
        g=np.stack([c[:,idx].sum(1) for idx in groups.values()],axis=1)
        err=g.sum(1)-delta;tol=np.maximum(.005,.02*np.abs(delta))
        # Group stability is independent of total closure; avoid cancellation.
        stability=np.full(len(w),np.inf) if prev is None else np.abs(g-prev).sum(1)
        good=(np.abs(err)<=tol)&(stability<=tol)&(np.abs(latent-delta)<=1e-5)
        records.append({'order':order,'delta':delta.tolist(),'closure':err.tolist(),'tolerance':tol.tolist(),'group_l1_refinement':None if prev is None else stability.tolist(),'pass':good.tolist()})
        prev=g
        if good.all():break
    return records
def main():
    brain,dqn=f.load()
    rows=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows'];groups={}
    for r in rows:groups.setdefault(r['group'],[]).append(r['channel'])
    pairs=json.loads(Path(sys.argv[1]).read_text());data=[]
    for pair in pairs:
        a,m0,z0,q0=sem.endpoint(pair['a'],brain,dqn);b,m1,z1,q1=sem.endpoint(pair['b'],brain,dqn)
        data.append((pair['kind'],a,b,m0,m1,z0,z1,q0,q1))
    # Compound synthetic contrasts from different original pairs, with native
    # valid endpoints but not claimed to represent consecutive live turns.
    for i,j in [(0,4),(1,5),(2,6)]:
        x=data[i];y=data[j]
        data.append((f'compound_{i}_{j}',x[1],y[2],x[3],y[4],x[5],y[6],x[7],y[8]))
    results=[];W=dqn.net.weight.detach()
    for kind,x0,x1,m0,m1,z0,z1,q0,q1 in data:
        common=np.flatnonzero(m0&m1);assert len(common)>=2
        a,b=map(int,common[np.argsort(q1.numpy()[common])[-2:][::-1]])
        w=torch.stack([W[a+1]-W[b+1],W[0],W[a+1]-W[1:][torch.tensor(m1)].mean(0)])
        records=audit(brain,x0,x1,w,groups)
        d=z1-z0;mt0=torch.tensor(m0);mt1=torch.tensor(m1)
        actual=np.array([float(d[a+1]-d[b+1]),float(d[0]),float(d[a+1]-d[1:][mt1].mean())])
        assert np.max(np.abs(np.array(records[-1]['delta'])-actual))<=1e-4
        r={'kind':kind,'actions':[a,b],'records':records};results.append(r)
        print('S42_GL_PAIR '+json.dumps(r,allow_nan=False),flush=True)
    n=sum(sum(r['records'][-1]['pass']) for r in results)
    report={'schema':'s42-gl-convergence-fictional-v1','scope':'10 fictional endpoint contrasts, 3 targets each. Exact frozen weights; independent quadrature refinement and closure. Compound endpoints not asserted consecutive. Path-dependent, not semantic validation. No private data.','pairs':results,'closed_stable':n,'targets':3*len(results)}
    Path('s42-gl-report.json').write_text(json.dumps(report,allow_nan=False))
    print('S42_GL_COMPLETE '+json.dumps({'closed_stable':n,'targets':3*len(results)}),flush=True)
if __name__=='__main__':main()
