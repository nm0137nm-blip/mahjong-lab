"""Single-state backward graph audit, including the actual gate-generating paths.
No alternative mahjong input, numerical integration or fitted model.
Scalar activations are exact observed secants with explicit zero intercept.
Products admit a family of exact local allocations; carrier_share is a
convention, not an identified causal quantity. Max ties share equally.
"""
import importlib.util,json,sys
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
p=Path(__file__).with_name('s42-backward-single.py')
spec=importlib.util.spec_from_file_location('single',p);single=importlib.util.module_from_spec(spec);spec.loader.exec_module(single)
f=single.f
original=single.paired
def scalar(x,z,kind,stats):
    u=x.detach()
    if kind=='softplus':
        v=F.softplus(u);base=np.log(2.);der=.5
    elif kind=='tanh':
        v=torch.tanh(u);base=0.;der=1.
    elif kind=='sigmoid':
        v=torch.sigmoid(u);base=.5;der=.25
    else:raise ValueError(kind)
    # Near zero, the derivative at zero is sufficient for double precision.
    k=torch.where(u.abs()>1e-8,(v-base)/u,torch.full_like(u,der))
    stats[kind]+=1
    return x*k+base,z*k+base
def product(x,z,g,h,share,stats):
    stats['product']+=1
    return (share*x*g.detach()+(1-share)*x.detach()*g,
            share*z*g.detach()+(1-share)*x.detach()*h)
def build(share):
    def paired(m,x,z,stats):
        if isinstance(m,nn.Sequential):
            for a in m:x,z=paired(a,x,z,stats)
            return x,z
        if isinstance(m,nn.Mish):
            g,h=scalar(x,z,'softplus',stats)
            g,h=scalar(g,h,'tanh',stats)
            stats['mish']+=1
            return product(x,z,g,h,share,stats)
        if isinstance(m,f.ChannelAttention):
            mask=(x.detach()==x.detach().amax(-1,keepdim=True)).to(x.dtype)
            mask=mask/mask.sum(-1,keepdim=True)
            avg,az=paired(m.shared_mlp,x.mean(-1),z.mean(-1),stats)
            mx,mz=paired(m.shared_mlp,(x*mask).sum(-1),(z*mask).sum(-1),stats)
            g,h=scalar(avg+mx,az+mz,'sigmoid',stats)
            stats['attention']+=1;stats['max_pool']+=1;stats['mean_pool']+=1
            return product(x,z,g.unsqueeze(-1),h.unsqueeze(-1),share,stats)
        if isinstance(m,f.ResBlock):
            y,v=paired(m.res_unit,x,z,stats)
            y,v=paired(m.ca,y,v,stats)
            y,v=x+y,z+v;stats['residual_add']+=1
            return (y,v) if m.pre_actv else paired(m.actv,y,v,stats)
        if isinstance(m,(nn.Conv1d,nn.BatchNorm1d,nn.Linear,nn.Flatten)):
            stats[type(m).__name__]+=1
            return f.fn(m,x),f.fn(m,z)
        raise TypeError(type(m))
    return paired
def main():
    brain,head=f.load();scenes=json.loads(Path(sys.argv[1]).read_text())
    names,data,parity=f.test_replay(brain,head,scenes)
    brain.double();head.double()
    registry=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows']
    keys=sorted(data);normal=[k for k in keys if k.startswith('round-')];other=[k for k in keys if not k.startswith('round-')]
    chosen=[normal[i] for i in np.linspace(0,len(normal)-1,12,dtype=int)]+other
    rows=[]
    for k in chosen:
        x,m,q=data[k]
        single.paired=original
        base=single.trace(brain,head,x,m,q,names,registry)
        variants={}
        for share in (1.,.75,.5):
            single.paired=build(share)
            r=single.trace(brain,head,x,m,q,names,registry)
            stats=r['operation_counts']
            f.require(stats['attention']==40 and stats['mish']==163 and stats['sigmoid']==40 and stats['product']==203 and stats['Linear']==161,'full gate computation counts')
            variants[str(share)]=r
            for t,v in r['targets'].items():
                old=base['targets'][t]
                f.require(abs(v['actual']-old['actual'])<1e-8,'same target')
                if share==1.:
                    f.require(max(abs(v['groups'][g]-old['groups'][g]) for g in v['groups'])<1e-8,'carrier convention equivalence')
                    f.require(abs(v['layer_offset_sum']-old['layer_offset_sum'])<1e-8,'carrier offset equivalence')
        single.paired=original
        brief={'scene':k,'actions':base['actions'],'operation_counts':variants['0.5']['operation_counts'],'targets':{}}
        for t,v in base['targets'].items():
            vs={s:r['targets'][t] for s,r in variants.items()}
            brief['targets'][t]={'actual':v['actual'],'variants':{s:{'groups':a['groups'],'input_sum':a['input_sum'],'layer_offset_sum':a['layer_offset_sum'],'head_bias':a['head_bias'],'closure':a['closure'],'max_layer_error':a['max_layer_error'],'group_l1_difference_from_carrier':sum(abs(a['groups'][g]-v['groups'][g]) for g in v['groups']),'offset_difference_from_carrier':a['layer_offset_sum']-v['layer_offset_sum']} for s,a in vs.items()}}
        print('S42_GATE_TRACE_SINGLE '+json.dumps(brief,allow_nan=False),flush=True)
        rows.append({'scene':k,'carrier':base,'variants':variants,'summary':brief})
    targets=[v for r in rows for a in r['variants'].values() for v in a['targets'].values()]
    result={'schema':'s42-full-gate-algebraic-trace-v1','scope':'16 fictional single-state traces, 3 exact multiplication allocation conventions. All actual gate-producing computations traced, including attention MLP, sigmoid, Mish softplus/tanh and observed max/mean pooling. Carrier-only matches previous trace. Local affine secants use scalar mathematical zero, not a hypothetical mahjong input. Product share and max-tie rules are conventions; exact conservation is not proof of causal semantic attribution. No external reference state or fitting.','parity':parity,'rows':rows,'count':len(rows),'targets':len(targets),'max_closure':max(abs(v['closure']) for v in targets),'max_layer_error':max(v['max_layer_error'] for v in targets)}
    Path('s42-gate-trace-report.json').write_text(json.dumps(result,allow_nan=False))
    print('S42_GATE_TRACE_COMPLETE '+json.dumps({k:result[k] for k in ('count','targets','max_closure','max_layer_error')}),flush=True)
if __name__=='__main__':main()
