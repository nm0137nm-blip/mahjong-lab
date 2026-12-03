"""Exact input-conditioned algebraic backward trace of a single S42 decision.
No alternative input, fitting, numerical integration or arbitrary residual repair.
For this observed input, Mish = x * tanh(softplus(x)); channel attention =
carrier * its observed gate. Freeze these actual factors for the affine trace.
The gates are still computed by the original model on the actual input. Their
dependence on the input is NOT a separately credited causal path in this
convention. Coefficients are input-dependent, not a global linear model.
"""
import importlib.util,json,sys
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
p=Path(__file__).with_name('s42-frozen-circuit.py')
spec=importlib.util.spec_from_file_location('frozen',p);f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
def paired(m,x,z,stats):
    # x is the real forward value. z computes the exact affine intercept for
    # this local operator with the same observed multiplicative factors.
    if isinstance(m,nn.Sequential):
        for a in m:x,z=paired(a,x,z,stats)
        return x,z
    if isinstance(m,nn.Mish):
        gate=torch.tanh(F.softplus(x.detach()))
        stats['mish']+=1
        return x*gate,z*gate
    if isinstance(m,f.ChannelAttention):
        u=x.detach()
        gate=torch.sigmoid(f.fn(m.shared_mlp,u.mean(-1))+f.fn(m.shared_mlp,u.amax(-1))).unsqueeze(-1)
        stats['attention']+=1
        return x*gate,z*gate
    if isinstance(m,f.ResBlock):
        y,v=paired(m.res_unit,x,z,stats)
        y,v=paired(m.ca,y,v,stats)
        y,v=x+y,z+v
        stats['residual_add']+=1
        return (y,v) if m.pre_actv else paired(m.actv,y,v,stats)
    if isinstance(m,(nn.Conv1d,nn.BatchNorm1d,nn.Linear,nn.Flatten)):
        stats[type(m).__name__]+=1
        return f.fn(m,x),f.fn(m,z)
    raise TypeError(type(m))
def trace(brain,head,x,m,q,names,registry):
    from collections import Counter
    xx=x.double().detach().requires_grad_(True);cuts=[xx];offsets=[];stats=Counter()
    modules=list(brain.encoder.net)+[brain.actv]
    for mod in modules:
        y,z=paired(mod,cuts[-1],torch.zeros_like(cuts[-1]),stats)
        cuts.append(y);offsets.append(z.detach())
    with torch.no_grad():
        direct=f.replay(brain,xx.detach(),True)
        qdouble=head(brain(xx.detach().clone()),torch.tensor(m)[None])[0]
    percut=[float((a.detach()-b).abs().max()) for a,b in zip(cuts,direct)]
    f.require(max(percut)<=1e-8,'double conditional forward vs original')
    f.require(float(np.max(np.abs(qdouble.numpy()[m]-q[m])))<=1e-4,'original float Q parity')
    ids=np.flatnonzero(m);a=int(ids[np.argmax(q[ids])]);b=int(ids[np.argsort(q[ids],kind='stable')[-2]]) if len(ids)>1 else None
    W=head.net.weight.detach();B=head.net.bias.detach();mt=torch.tensor(m)
    weights=[W[0],W[0]+W[a+1]-W[1:][mt].mean(0)]
    biases=[B[0],B[0]+B[a+1]-B[1:][mt].mean()]
    labels=['V','top_Q'];actual=[float(F.linear(cuts[-1].detach(),W,B)[0,0]),float(qdouble[a])]
    if b is not None:
        weights.append(W[a+1]-W[b+1]);biases.append(B[a+1]-B[b+1]);labels.append('top_gap');actual.append(float(qdouble[a]-qdouble[b]))
    groups={}
    for r in registry:groups.setdefault(r['group'],[]).append(r['channel'])
    out={}
    for i,(label,w,bias) in enumerate(zip(labels,weights,biases)):
        target=(cuts[-1]*w).sum()+bias
        gradients=torch.autograd.grad(target,cuts,retain_graph=i+1<len(labels))
        values=[float((g*c).sum()) for g,c in zip(gradients,cuts)]
        # Offsets are propagated through the same actual downstream coefficients.
        local=[float((g*z).sum()) for g,z in zip(gradients[1:],offsets)]
        layer_error=[values[j+1]-values[j]-local[j] for j in range(len(local))]
        bychannel=(gradients[0]*cuts[0]).detach()[0].sum(-1).numpy()
        inputsum=float(bychannel.sum());total=inputsum+sum(local)+float(bias)
        f.require(abs(float(target)-actual[i])<=1e-8,'head target parity')
        f.require(max(map(abs,layer_error))<=1e-8,'local backward conservation')
        f.require(abs(total-actual[i])<=1e-8,'global backward conservation')
        out[label]={'actual':actual[i],'input_sum':inputsum,'head_bias':float(bias),'layer_offset_sum':sum(local),'reconstructed':total,'closure':total-actual[i],'max_layer_error':max(map(abs,layer_error)),'layers':[{'name':name,'activation_weighted_sum':v,'offset_to_next':local[j] if j<len(local) else None,'local_error_to_next':layer_error[j] if j<len(local) else None} for j,(name,v) in enumerate(zip(names,values))],'groups':{g:float(bychannel[idx].sum()) for g,idx in groups.items()},'channels':bychannel.tolist()}
    return {'actions':[a,b],'max_double_cut_error':max(percut),'operation_counts':dict(stats),'targets':out}
def main():
    brain,head=f.load();scenes=json.loads(Path(sys.argv[1]).read_text())
    names,data,parity=f.test_replay(brain,head,scenes)
    brain.double();head.double()
    registry=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows']
    f.require([r['channel'] for r in registry]==list(range(1012)),'all channels')
    keys=sorted(data);normal=[k for k in keys if k.startswith('round-')];other=[k for k in keys if not k.startswith('round-')]
    chosen=[normal[i] for i in np.linspace(0,len(normal)-1,12,dtype=int)]+other
    f.require(len(chosen)==len(set(chosen)) and len(chosen)>=12,'deterministic distinct fixtures')
    rows=[]
    for k in chosen:
        x,m,q=data[k];r=trace(brain,head,x,m,q,names,registry);r['scene']=k;rows.append(r)
        brief={'scene':k,'actions':r['actions'],'max_double_cut_error':r['max_double_cut_error'],'operation_counts':r['operation_counts'],'targets':{n:{a:b for a,b in v.items() if a not in ('layers','channels')} for n,v in r['targets'].items()}}
        print('S42_BACKWARD_SINGLE '+json.dumps(brief,allow_nan=False),flush=True)
    targets=[v for r in rows for v in r['targets'].values()]
    result={'schema':'s42-input-conditioned-exact-affine-trace-v1','scope':'Single actual fictional decision per trace. No external reference state, hybrid input or numerical integration. Exact algebra conditional on actual Mish and attention factors. Attention gate computations are inspected forward but gate influence is not separately allocated. Bias remains explicit; coefficients depend on observed input; this is not a unique causal or semantic explanation. Layer quantities are successive equivalent representations, not additive across layers except offsets. Full channel and layer sums are in report.','parity':parity,'rows':rows,'count':len(rows),'targets':len(targets),'max_closure':max(abs(v['closure']) for v in targets),'max_layer_error':max(v['max_layer_error'] for v in targets)}
    Path('s42-backward-single-report.json').write_text(json.dumps(result,allow_nan=False))
    print('S42_BACKWARD_SINGLE_COMPLETE '+json.dumps({k:result[k] for k in ('count','targets','max_closure','max_layer_error')}),flush=True)
if __name__=='__main__':main()
