"""Frozen S42 circuit replay and path attribution, public fictional states only."""
import base64, hashlib, json, os, sys, importlib.util
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
import onnxruntime as ort
sys.path.insert(0,os.environ['MORTAL_SOURCE']+'/mortal')
from model import Brain,DQN,ResBlock,ChannelAttention
from libriichi.state import PlayerState
def require(ok,msg):
    if not ok: raise AssertionError(msg)
def fn(m,x):
    if isinstance(m,nn.Sequential):
        for a in m: x=fn(a,x)
        return x
    if isinstance(m,nn.Conv1d): return F.conv1d(x,m.weight,m.bias,m.stride,m.padding,m.dilation,m.groups)
    if isinstance(m,nn.BatchNorm1d): return F.batch_norm(x,m.running_mean,m.running_var,m.weight,m.bias,False,0.,m.eps)
    if isinstance(m,nn.Mish): return F.mish(x,inplace=False)
    if isinstance(m,nn.Linear): return F.linear(x,m.weight,m.bias)
    if isinstance(m,nn.Flatten): return torch.flatten(x,m.start_dim,m.end_dim)
    if isinstance(m,ChannelAttention):
        w=torch.sigmoid(fn(m.shared_mlp,x.mean(-1))+fn(m.shared_mlp,x.amax(-1)))
        return x*w.unsqueeze(-1)
    if isinstance(m,ResBlock):
        y=x+fn(m.ca,fn(m.res_unit,x))
        return y if m.pre_actv else fn(m.actv,y)
    raise TypeError(type(m))
def replay(brain,x,keep=False):
    cuts=[x]
    for m in brain.encoder.net: cuts.append(fn(m,cuts[-1]))
    cuts.append(fn(brain.actv,cuts[-1]))
    return cuts if keep else cuts[-1]
def load():
    torch.set_num_threads(2)
    for p,sha in [('S42_PTH','e5f6955b6f19007fd65315e53291b36994493046bc118b991b959e9dc596d660'),('S42_ONNX','30381bf21389e2d25d3edf48fed11bf772336ef3daeee67d1bdae7fb9dd30cb4')]:
        require(hashlib.sha256(Path(os.environ[p]).read_bytes()).hexdigest()==sha,'pinned model '+p)
    brain=Brain(conv_channels=192,num_blocks=40,is_oracle=False,version=4)
    dqn=DQN(version=4)
    ck=torch.load(os.environ['S42_PTH'],map_location='cpu',weights_only=True)
    for mod,preferred in ((brain,('brain','mortal')),(dqn,('dqn',))):
        keys=set(mod.state_dict());matches=[k for k in preferred if isinstance(ck.get(k),dict) and set(ck[k])==keys]
        if not matches:matches=[k for k,v in ck.items() if isinstance(v,dict) and set(v)==keys]
        require(len(matches)==1,'checkpoint dictionary')
        mod.load_state_dict(ck[matches[0]],strict=True)
        mod.eval().requires_grad_(False)
    del ck
    return brain,dqn
def test_replay(brain,dqn,scenes):
    opts=ort.SessionOptions();opts.intra_op_num_threads=2
    opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    sess=ort.InferenceSession(os.environ['S42_ONNX'],sess_options=opts,providers=['CPUExecutionProvider'])
    modules=list(brain.encoder.net)+[brain.actv]
    names=['input']+[f'{i:02d}-{type(m).__name__}' for i,m in enumerate(modules)]
    require(sum(isinstance(m,ResBlock) for m in modules)==40,'40 residual blocks')
    errors=np.zeros(len(names));maxq=0.;maxonnx=0.;count=0;legal=0;data={}
    for case in scenes:
        st=PlayerState(case['seat']);expected={d['eventIndex']:d for d in case['decisions']}
        seen=set()
        for i,event in enumerate(case['events']):
            act=st.update(json.dumps(event));require(bool(act.can_act)==(i in expected),'fixture eligibility')
            if not act.can_act:continue
            seen.add(i);o,m=st.encode_obs(4,False)
            o=np.asarray(o,np.float32);m=np.asarray(m,bool)
            raw=base64.b64decode(expected[i]['raw'])
            bo=np.frombuffer(raw[:1012*34*4],'<f4').reshape(1012,34)
            bm=np.frombuffer(raw[1012*34*4:],np.uint8).astype(bool)
            require(np.array_equal(o,bo) and np.array_equal(m,bm),'native/WASM parity')
            x=torch.tensor(o)[None];mask=torch.tensor(m)[None];actual=[x.clone()]
            hooks=[mod.register_forward_hook(lambda mod,inp,out:actual.append(out.detach().clone())) for mod in modules]
            try:
                with torch.no_grad():h=brain(x);q=dqn(h,mask)
            finally:
                for hook in hooks:hook.remove()
            with torch.no_grad():
                cuts=replay(brain,x,True);v,a=F.linear(cuts[-1],dqn.net.weight,dqn.net.bias).split((1,46),-1)
                eq=(v+a-a.masked_fill(~mask,0).sum(-1,keepdim=True)/mask.sum(-1,keepdim=True)).masked_fill(~mask,-torch.inf)
            require(len(actual)==len(cuts)==len(names),'all cuts')
            for k,(u,w) in enumerate(zip(actual,cuts)):
                require(u.shape==w.shape and torch.isfinite(w).all(),'cut finite')
                errors[k]=max(errors[k],float((u-w).abs().max()))
            oq=sess.run(['q'],{'obs':bo[None],'mask':bm[None]})[0][0]
            require(torch.isneginf(eq[~mask]).all() and np.isneginf(oq[~m]).all(),'illegal mask')
            maxq=max(maxq,float((eq[mask]-q[mask]).abs().max()))
            maxonnx=max(maxonnx,float(np.abs(eq.numpy()[0,m]-oq[m]).max()))
            require(max(errors)<=1e-4 and maxq<=1e-4 and maxonnx<=1e-4,'layer/head/ONNX replay parity')
            require(int(eq.argmax())==int(q.argmax())==int(oq.argmax()),'argmax parity')
            data[case['name']]=(x,m,q.numpy()[0]);count+=1;legal+=int(m.sum())
        require(seen==set(expected),'fixture coverage')
    require(count==100,'expected fixture count')
    return names,data,{'decisions':count,'legal_q':legal,'cut_errors':dict(zip(names,errors.tolist())),'q_error':maxq,'onnx_q_error':maxonnx,'parameters':sum(p.numel() for p in brain.parameters())+sum(p.numel() for p in dqn.parameters())}
def path_attribution(brain,dqn,x0,x1,a,b,steps):
    # One scalar fixed legal action contrast; dueling V and mask mean cancel.
    # Discrete line integral at each cut, along the actual nonlinear input path.
    w=(dqn.net.weight[a+1]-dqn.net.weight[b+1]).detach()
    bias=(dqn.net.bias[a+1]-dqn.net.bias[b+1]).detach()
    prev=None;acc=None;ends=[]
    for k in range(steps+1):
        x=(x0+(x1-x0)*(k/steps)).detach().requires_grad_(True)
        cuts=replay(brain,x,True);target=(cuts[-1]*w).sum()+bias
        grads=torch.autograd.grad(target,cuts,allow_unused=False)
        vals=[c.detach().double() for c in cuts];gs=[g.detach().double() for g in grads]
        if k==0 or k==steps: ends.append(float(target.detach()))
        if prev is not None:
            pv,pg=prev
            for i,(v,g,p,oldg) in enumerate(zip(vals,gs,pv,pg)):
                acc[i]+=(v-p)*(g+oldg)*.5
        else:acc=[torch.zeros_like(v) for v in vals]
        prev=vals,gs
    delta=ends[1]-ends[0]
    closure=[float(t.sum())-delta for t in acc]
    return delta,closure,acc
def main():
    brain,dqn=load()
    scenes=json.loads(Path(sys.argv[1]).read_text())
    names,data,report=test_replay(brain,dqn,scenes)
    print('S42_CIRCUIT_REPLAY_PASS '+json.dumps(report,allow_nan=False),flush=True)
    pairs=[
      ('score','round-0-0-seat-0-scores-25000-25000-25000-25000','round-0-0-seat-0-scores-42000-12000-26000-20000'),
      ('score','round-1-3-seat-0-scores-25000-25000-25000-25000','round-1-3-seat-0-scores-31000-21000-31000-17000'),
      ('round','round-0-0-seat-0-scores-25000-25000-25000-25000','round-1-0-seat-0-scores-25000-25000-25000-25000')]
    out=[]
    for kind,key0,key1 in pairs:
        x0,m0,q0=data[key0];x1,m1,q1=data[key1]
        require(np.array_equal(m0,m1) and m0.sum()>=2,'same legal mask pair')
        idx=np.flatnonzero(m0)
        a,b=map(int,idx[np.argsort(q0[idx])[-2:][::-1]])
        expected=float((q1[a]-q1[b])-(q0[a]-q0[b]))
        require(not torch.equal(x0,x1),'distinct encoded states')
        for steps in (8,16,32,64,128):
            delta,closure,acc=path_attribution(brain,dqn,x0,x1,a,b,steps)
            require(abs(delta-expected)<=1e-4,'path endpoints match actual Q')
            tol=max(.005,.02*abs(delta))
            if max(map(abs,closure))<=tol:break
        row={'kind':kind,'source':key0,'target':key1,'fixed_actions':[a,b],'contrast_delta':delta,'steps':steps,'tolerance':tol,'max_closure_error':max(map(abs,closure)),'closure_pass':max(map(abs,closure))<=tol,'cut_signed_error':dict(zip(names,closure)),'cut_abs_attribution':dict(zip(names,[float(t.abs().sum()) for t in acc]))}
        if row['closure_pass']:
            cs=acc[0][0].sum(-1).numpy();nz=torch.any(x0!=x1,dim=-1)[0].numpy()
            require(float(np.abs(cs[~nz]).max(initial=0))<=1e-12,'unchanged input zero attribution')
            row['changed_input_channels']=int(nz.sum())
            row['input_channel_signed_attribution']={str(i):float(cs[i]) for i in np.flatnonzero(nz)}
        print('S42_CIRCUIT_PAIR '+json.dumps(row,allow_nan=False),flush=True)
        out.append(row)
    result={'schema':'s42-frozen-circuit-v1','scope':'Synthetic legal endpoints only; intermediate interpolation need not be a legal mahjong state. Fixed action contrast, not absolute Q. Layer sums are alternative views of the same effect, not additive across layers. Path attribution is baseline-dependent, not semantic or causal proof. No fitting.','replay':report,'pairs':out}
    Path('s42-circuit-report.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    print('S42_CIRCUIT_COMPLETE '+json.dumps({'replay_pass':True,'pairs_closed':sum(x['closure_pass'] for x in out),'pairs':len(out)}),flush=True)
if __name__=='__main__':main()
