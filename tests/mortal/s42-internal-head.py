"""Synthetic-only audit of the exact S42 v4 Q head. No training or real match data.
The 1024-dimensional post-Mish Brain output is the input to DQN.net.
An orthonormal basis of the span of the V weight and action-weight contrasts
is sufficient for all legal masks; it is not a basis of named mahjong concepts.
"""
import base64,hashlib,json,os,sys
from pathlib import Path
import numpy as np

def require(ok,msg):
    if not ok: raise AssertionError(msg)
def basis(W):
    W=np.asarray(W,np.float64)
    require(W.shape==(47,1024) and np.isfinite(W).all(),'head shape')
    # Use differences to a fixed action rather than a global mean, so the
    # null direction common to all action scores cancels explicitly.
    D=W[2:]-W[1]
    effective=np.vstack([W[0],D])
    u,s,vh=np.linalg.svd(effective,full_matrices=False)
    tol=max(effective.shape)*np.finfo(np.float64).eps*s[0]
    r=int(np.sum(s>tol))
    require(0<r<=46,'effective rank')
    B=vh[:r].T
    require(np.max(np.abs(B.T@B-np.eye(r)))<1e-10,'orthonormal basis')
    require(np.max(np.abs(effective-effective@B@B.T))<1e-10*max(1,float(np.abs(effective).max())),'row span')
    return B,s,r

def evaluate(H,mask,W,b):
    H=np.asarray(H,np.float64);mask=np.asarray(mask,bool)
    require(H.ndim==2 and H.shape[1]==1024 and mask.shape==(len(H),46) and mask.any(1).all(),'batch shapes')
    require(np.isfinite(H).all(),'finite representation')
    z=H@W.T+b
    V=z[:,0]; A=z[:,1:]
    q=V[:,None]+A-np.where(mask,A,0).sum(1,keepdims=True)/mask.sum(1,keepdims=True)
    return np.where(mask,q,-np.inf),V,A

def selftest():
    rng=np.random.default_rng(42)
    for n in (1,17,53):
        W=rng.normal(size=(47,1024));b=rng.normal(size=47)
        # Include an exact rank-deficient case with shared action component.
        if n==17:W[2:]=W[1]
        B,s,r=basis(W)
        H=rng.normal(size=(n,1024));mask=rng.random((n,46))>.5
        mask[:,0]=True;mask[0,:]=False;mask[0,0]=True
        q,V,A=evaluate(H,mask,W,b)
        p,VP,AP=evaluate(H@B@B.T,mask,W,b)
        require(np.max(np.abs(q[mask]-p[mask]))<1e-9,'projection parity')
        require(np.max(np.abs(np.where(mask,q,0).sum(1)/mask.sum(1)-V))<1e-10,'legal mean V')
        require(np.array_equal(q.argmax(1),p.argmax(1)),'argmax parity')
        require(np.isneginf(p[~mask]).all(),'illegal mask')
        if n==17:require(r==1,'rank-deficient span')
    print('S42_HEAD_MATH_SYNTHETIC_PASS',flush=True)

def main():
    selftest()
    import torch
    import onnxruntime as ort
    from libriichi.state import PlayerState
    sys.path.insert(0,os.environ['MORTAL_SOURCE']+'/mortal')
    from model import Brain,DQN
    torch.set_num_threads(2)
    pth=Path(os.environ['S42_PTH']);onnx=Path(os.environ['S42_ONNX'])
    for p,digest in ((pth,'e5f6955b6f19007fd65315e53291b36994493046bc118b991b959e9dc596d660'),(onnx,'30381bf21389e2d25d3edf48fed11bf772336ef3daeee67d1bdae7fb9dd30cb4')):
        require(hashlib.sha256(p.read_bytes()).hexdigest()==digest,'pinned model digest')
    brain=Brain(conv_channels=192,num_blocks=40,is_oracle=False,version=4)
    dqn=DQN(version=4)
    ck=torch.load(pth,map_location='cpu',weights_only=True)
    for mod,preferred in ((brain,('brain','mortal')),(dqn,('dqn',))):
        keys=set(mod.state_dict());matches=[k for k in preferred if isinstance(ck.get(k),dict) and set(ck[k])==keys]
        if not matches:matches=[k for k,v in ck.items() if isinstance(v,dict) and set(v)==keys]
        require(len(matches)==1,'exact checkpoint state dictionary')
        mod.load_state_dict(ck[matches[0]],strict=True)
    del ck
    brain.eval();dqn.eval()
    W=dqn.net.weight.detach().numpy().astype(np.float64);b=dqn.net.bias.detach().numpy().astype(np.float64)
    B,s,r=basis(W)
    opts=ort.SessionOptions();opts.intra_op_num_threads=2
    opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    session=ort.InferenceSession(str(onnx),sess_options=opts,providers=['CPUExecutionProvider'])
    scenes=json.loads(Path(sys.argv[1]).read_text())
    H=[];counts={'scenes':len(scenes),'decisions':0,'legal_q_values':0,'mismatches':0}
    err={'obs':0.,'head':0.,'projected_head':0.,'value_mean':0.,'pytorch_onnx':0.,'projected_value':0.}
    for case in scenes:
        st=PlayerState(case['seat']);expected={d['eventIndex']:d for d in case['decisions']}
        seen=set()
        for i,event in enumerate(case['events']):
            act=st.update(json.dumps(event))
            require(bool(act.can_act)==(i in expected),'native fixture action eligibility')
            if not act.can_act:continue
            seen.add(i);obs,mask=st.encode_obs(4,False)
            obs=np.asarray(obs,dtype=np.float32);mask=np.asarray(mask,bool)
            raw=base64.b64decode(expected[i]['raw'])
            bo=np.frombuffer(raw[:1012*34*4],dtype='<f4').reshape(1012,34)
            bm=np.frombuffer(raw[1012*34*4:],dtype=np.uint8).astype(bool)
            require(np.array_equal(mask,bm),'native/WASM mask')
            err['obs']=max(err['obs'],float(np.abs(obs-bo).max()))
            require(err['obs']<=1e-6,'native/WASM observation')
            with torch.inference_mode():
                h=brain(torch.from_numpy(obs.copy())[None])
                tq=dqn(h,torch.from_numpy(mask.copy())[None]).numpy()[0]
            require(h.shape==(1,1024),'post-activation latent shape')
            z=h.numpy().astype(np.float64);H.append(z[0])
            q,V,A=evaluate(z,mask[None],W,b);qp,VP,AP=evaluate(z@B@B.T,mask[None],W,b)
            oq=session.run(['q'],{'obs':bo[None],'mask':bm[None]})[0][0]
            require(np.isfinite(tq[mask]).all() and np.isfinite(oq[mask]).all(),'finite legal Q')
            require(np.isneginf(tq[~mask]).all() and np.isneginf(oq[~mask]).all(),'illegal Q mask')
            err['head']=max(err['head'],float(np.abs(tq[mask]-q[0,mask]).max()))
            err['projected_head']=max(err['projected_head'],float(np.abs(q[0,mask]-qp[0,mask]).max()))
            err['value_mean']=max(err['value_mean'],abs(float(q[0,mask].mean()-V[0])))
            err['projected_value']=max(err['projected_value'],abs(float(V[0]-VP[0])))
            err['pytorch_onnx']=max(err['pytorch_onnx'],float(np.abs(tq[mask]-oq[mask]).max()))
            require(err['head']<=1e-4 and err['pytorch_onnx']<=1e-4,'checkpoint/ONNX parity')
            require(err['projected_head']<=1e-9 and err['projected_value']<=1e-9 and err['value_mean']<=1e-9,'projection parity')
            require(int(tq.argmax())==int(oq.argmax())==int(q.argmax())==int(qp.argmax()),'best action parity')
            counts['decisions']+=1;counts['legal_q_values']+=int(mask.sum())
        require(seen==set(expected),'fixture coverage')
    require(counts['decisions']>0,'empty fixtures')
    H=np.asarray(H);active=H@B;mu=H.mean(0);sd=H.std(0)
    report={'schema':'s42-internal-head-synthetic-v1','scope':'Fictional fixture observations only; no private data or actual corpus replay. Post-Mish representation, not preactivation. Rank is algebraic head dimension, not number of independent semantic concepts.','counts':counts,'errors':err,'latent_width':1024,'head_outputs':47,'effective_rank':r,'contrast_rank':int(np.linalg.matrix_rank(W[2:]-W[1])),'effective_singular_values':s.tolist(),'synthetic_latent_sd_quantiles':np.quantile(sd,[0,.25,.5,.75,1]).tolist(),'synthetic_projected_sd_quantiles':np.quantile(active.std(0),[0,.25,.5,.75,1]).tolist()}
    print('S42_INTERNAL_HEAD_PASS '+json.dumps(report,allow_nan=False),flush=True)
if __name__=='__main__':
    if '--selftest' in sys.argv:selftest()
    else:main()
