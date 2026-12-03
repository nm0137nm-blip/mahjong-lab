"""Trace actual S42 Q to source-defined observation groups, not a surrogate."""
import importlib.util,json,base64,sys
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
p=Path(__file__).with_name('s42-frozen-circuit.py')
spec=importlib.util.spec_from_file_location('frozen',p);f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
from libriichi.state import PlayerState
def require(ok,msg):
    if not ok:raise AssertionError(msg)
def endpoint(e,brain,dqn):
    st=PlayerState(e['seat'])
    for i,event in enumerate(e['events']):
        act=st.update(json.dumps(event))
    require(i==e['eventIndex'] and act.can_act,'final decision')
    obs,mask=st.encode_obs(4,False);obs=np.asarray(obs,np.float32);mask=np.asarray(mask,bool)
    raw=base64.b64decode(e['raw'])
    require(np.array_equal(obs,np.frombuffer(raw[:1012*34*4],'<f4').reshape(1012,34)) and np.array_equal(mask,np.frombuffer(raw[1012*34*4:],np.uint8).astype(bool)),'WASM/native parity')
    x=torch.tensor(obs)[None]
    with torch.no_grad():
        h=brain(x.clone());z=dqn.net(h)[0];q=dqn(h,torch.tensor(mask)[None])[0]
    return x,mask,z,q
def integrate(brain,x0,x1,w,steps):
    # w: target-by-latent matrix; independent scalar gradients per target.
    prev=None;tot=None;end=[]
    for k in range(steps+1):
        x=(x0+(x1-x0)*(k/steps)).detach().requires_grad_(True)
        h=f.replay(brain,x);ys=F.linear(h,w)[0]
        gx=[];gh=[]
        for i,y in enumerate(ys):
            a,b=torch.autograd.grad(y,(x,h),retain_graph=i+1<len(ys))
            gx.append(a.detach().double());gh.append(b.detach().double())
        grads=[torch.stack(gx),torch.stack(gh)]
        vals=[x.detach().double(),h.detach().double()]
        if k==0 or k==steps:end.append(ys.detach().double())
        if prev:
            pv,pg=prev
            for i,(v,g,ov,og) in enumerate(zip(vals,grads,pv,pg)):tot[i]+=(v-ov)*(g+og)/2
        else:tot=[torch.zeros_like(g) for g in grads]
        prev=vals,grads
    delta=end[1]-end[0]
    errs=[t.flatten(1).sum(1)-delta for t in tot]
    return delta.numpy(),[e.numpy() for e in errs],tot
def main():
    brain,dqn=f.load();W=dqn.net.weight.detach()
    registry=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())
    rows=registry['rows'];require([r['channel'] for r in rows]==list(range(1012)),'map coverage')
    require(len({r['label'] for r in rows})==1012,'unique labels')
    groups={}
    for r in rows:groups.setdefault(r['group'],[]).append(r['channel'])
    pairs=json.loads(Path(sys.argv[1]).read_text());results=[]
    require(len(pairs)==7,'fixture pair count')
    for pair in pairs:
        x0,m0,z0,q0=endpoint(pair['a'],brain,dqn);x1,m1,z1,q1=endpoint(pair['b'],brain,dqn)
        changed=torch.any(x0!=x1,dim=-1)[0].numpy()
        require(changed.any(),'distinct observations')
        common=np.flatnonzero(m0&m1);require(len(common)>=2,'common legal actions')
        a,b=map(int,common[np.argsort(q0.numpy()[common])[-2:][::-1]])
        same=np.array_equal(m0,m1)
        names=['fixed_action_gap','state_value']
        weights=[W[a+1]-W[b+1],W[0]]
        exact=[float((q1[a]-q1[b])-(q0[a]-q0[b])),float(z1[0]-z0[0])]
        if same:
            meanW=W[1:][torch.tensor(m0)].mean(0)
            weights.append(W[a+1]-meanW);names.append('centered_advantage')
            exact.append(float((q1[a]-z1[0])-(q0[a]-z0[0])))
        # Confirm mapped channels against known endpoint encoding changes.
        if pair['kind'].startswith('score'):
            require(set(np.flatnonzero(changed)).issubset(set(groups['score'])),'score mapping')
        if pair['kind']=='round':
            require(set(np.flatnonzero(changed)).issubset(set(groups['round'])),'round mapping')
        if pair['kind']=='dora_indicator':
            require(changed[28:35].any(),'dora mapping')
        if pair['kind']=='concealed_tile':
            require(changed[:7].any(),'hand mapping')
        if pair['kind'].startswith('opponent_'):
            require(changed[132:717].any(),'opponent river mapping')
        exact=np.array(exact)
        for steps in (8,16,32,64,128):
            delta,errs,tot=integrate(brain,x0,x1,torch.stack(weights),steps)
            require(np.max(np.abs(delta-exact))<=1e-4,'actual head target endpoint parity')
            tol=np.maximum(.005,.02*np.abs(exact))
            if all(np.all(np.abs(e)<=tol) for e in errs):break
        entries={}
        for i,name in enumerate(names):
            passed=all(abs(e[i])<=tol[i] for e in errs)
            e={'actual_delta':float(exact[i]),'input_closure_error':float(errs[0][i]),'latent_closure_error':float(errs[1][i]),'tolerance':float(tol[i]),'pass':bool(passed)}
            if passed:
                c=tot[0][i,0].sum(-1).numpy()
                require(float(np.abs(c[~changed]).max(initial=0))<=1e-12,'unchanged channels zero')
                e['groups']={k:float(c[v].sum()) for k,v in groups.items()}
                e['changed_channels']={str(j):float(c[j]) for j in np.flatnonzero(changed)}
            entries[name]=e
        r={'kind':pair['kind'],'actions':[a,b],'same_mask':bool(same),'changed_channels':np.flatnonzero(changed).tolist(),'steps':steps,'targets':entries}
        if same:
            actual=float(q1[a]-q0[a]);require(abs(actual-exact[1]-exact[2])<1e-5,'absolute Q = V + centered advantage')
            r['absolute_q_delta']=actual
            if entries['state_value']['pass'] and entries['centered_advantage']['pass']:
                r['absolute_q_group_attribution']={k:entries['state_value']['groups'][k]+entries['centered_advantage']['groups'][k] for k in groups}
                r['absolute_q_group_closure']=sum(r['absolute_q_group_attribution'].values())-actual
        print('S42_SEMANTIC_PAIR '+json.dumps(r,allow_nan=False),flush=True);results.append(r)
    total=sum(len(r['targets']) for r in results);passed=sum(e['pass'] for r in results for e in r['targets'].values())
    result={'schema':'s42-source-channel-attribution-v1','scope':'Pinned actual S42, seven fictional endpoint pairs. Path between endpoints can be off-manifold. Groups are encoded representations, not independent causes; correlated derived channels intentionally kept separate. Absolute Q decomposition only when legal masks agree. No training or corpus claims.','registry_groups':{k:len(v) for k,v in groups.items()},'pairs':results,'targets':total,'closed':passed}
    Path('s42-semantic-report.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    print('S42_SEMANTIC_COMPLETE '+json.dumps({'pairs':len(results),'targets':total,'closed':passed}),flush=True)
    require(total==passed,'attribution closure failed; do not interpret failing targets')
if __name__=='__main__':main()
