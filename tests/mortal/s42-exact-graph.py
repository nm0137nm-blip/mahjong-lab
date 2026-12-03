"""Exact single-state backward dependency graph, preserving all interactions.
No allocation, fitted weights, alternative input, or numerical integration.
Every tensor operator records its actual operands and checkpoint parameter paths.
Scalar expansion independently checks representative cells of every graph node.
"""
import importlib.util,json,sys,math
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
p=Path(__file__).with_name('s42-frozen-circuit.py')
spec=importlib.util.spec_from_file_location('frozen',p);f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)
class Graph:
    def __init__(self,brain,head):
        self.nodes=[];self.val=[];self.mods={}
        for prefix,model in [('brain',brain),('head',head)]:
            self.mods.update({id(m):prefix+'.'+k for k,m in model.named_modules()})
        self.params={prefix+'.'+k:v.detach().numpy() for prefix,model in [('brain',brain),('head',head)] for k,v in model.state_dict().items()}
    def put(self,op,parents,y,**attrs):
        i=len(self.nodes)
        f.require(all(0<=j<i for j in parents),'DAG topological order')
        f.require(torch.isfinite(y).all(),'finite graph node')
        self.nodes.append({'id':i,'op':op,'parents':parents,'shape':list(y.shape),'attrs':attrs})
        self.val.append(y.detach())
        return i
    def unary(self,op,i,fn,**attrs):return self.put(op,[i],fn(self.val[i]),**attrs)
    def binary(self,op,i,j,fn):return self.put(op,[i,j],fn(self.val[i],self.val[j]))
    def mod(self,m,i):
        x=self.val[i]
        if isinstance(m,nn.Sequential):
            for a in m:i=self.mod(a,i)
            return i
        if isinstance(m,nn.Mish):
            s=self.unary('softplus',i,F.softplus)
            t=self.unary('tanh',s,torch.tanh)
            return self.binary('multiply',i,t,torch.mul)
        if isinstance(m,f.ChannelAttention):
            a=self.unary('mean_last',i,lambda x:x.mean(-1))
            b=self.unary('max_last',i,lambda x:x.amax(-1))
            a=self.mod(m.shared_mlp,a);b=self.mod(m.shared_mlp,b)
            z=self.binary('add',a,b,torch.add)
            z=self.unary('sigmoid',z,torch.sigmoid)
            z=self.unary('unsqueeze_last',z,lambda x:x.unsqueeze(-1))
            return self.binary('multiply',i,z,torch.mul)
        if isinstance(m,f.ResBlock):
            r=self.mod(m.res_unit,i);r=self.mod(m.ca,r)
            y=self.binary('add',i,r,torch.add)
            return y if m.pre_actv else self.mod(m.actv,y)
        if isinstance(m,nn.Conv1d):
            f.require(m.groups==1 and m.padding_mode=='zeros','supported conv')
            return self.unary('conv1d',i,lambda x:f.fn(m,x),param=self.mods[id(m)],stride=m.stride[0],pad=m.padding[0],dilation=m.dilation[0],bias=m.bias is not None)
        if isinstance(m,nn.BatchNorm1d):
            f.require(not m.training and m.affine,'inference batchnorm')
            return self.unary('batchnorm',i,lambda x:f.fn(m,x),param=self.mods[id(m)],eps=m.eps)
        if isinstance(m,nn.Linear):
            return self.unary('linear',i,lambda x:f.fn(m,x),param=self.mods[id(m)],bias=m.bias is not None)
        if isinstance(m,nn.Flatten):
            f.require(m.start_dim==1 and m.end_dim==-1,'flatten layout')
            return self.unary('flatten',i,lambda x:torch.flatten(x,1))
        raise TypeError(type(m))
    def cell(self,i,idx):
        """Return scalar formula, direct operand coordinates, observed values.
        A parameter leaf is referenced by exact checkpoint key and coordinate.
        Multiplication returns both factors without allocating their product.
        """
        n=self.nodes[i];op=n['op'];at=n['attrs'];par=n['parents'];vv=self.val
        def leaf(j,ix):
            ix=tuple(map(int,ix));return {'node':j,'index':list(ix),'value':float(vv[j][ix])}
        def param(key,ix):
            ix=tuple(map(int,ix));return {'parameter':key,'index':list(ix),'value':float(self.params[key][ix])}
        if op=='input':return {'formula':'encoded_input','value':float(vv[i][idx]),'operands':[]}
        j=par[0]
        if op in ('conv1d','linear'):
            key=at['param'];terms=[]
            if op=='linear':
                batch,o=idx
                for k in range(vv[j].shape[-1]):terms.append([leaf(j,(batch,k)),param(key+'.weight',(o,k))])
                bias=param(key+'.bias',(o,)) if at['bias'] else None
            else:
                batch,o,t=idx;w=self.params[key+'.weight']
                for k in range(w.shape[1]):
                    for u in range(w.shape[2]):
                        loc=t*at['stride']-at['pad']+u*at['dilation']
                        if 0<=loc<vv[j].shape[-1]:terms.append([leaf(j,(batch,k,loc)),param(key+'.weight',(o,k,u))])
                bias=param(key+'.bias',(o,)) if at['bias'] else None
            value=math.fsum(a['value']*b['value'] for a,b in terms)+(bias['value'] if bias else 0.)
            return {'formula':'sum_of_products_plus_bias','value':value,'terms':terms,'bias':bias}
        if op=='batchnorm':
            key=at['param'];c=idx[1];a=leaf(j,idx)
            w,b,mu,var=[param(key+'.'+k,(c,)) for k in ('weight','bias','running_mean','running_var')]
            value=(a['value']-mu['value'])/math.sqrt(var['value']+at['eps'])*w['value']+b['value']
            return {'formula':'(x-mean)/sqrt(var+eps)*weight+bias','value':value,'operands':[a,w,b,mu,var],'eps':at['eps']}
        if op in ('multiply','add','subtract'):
            def ix_for(k):
                shape=vv[k].shape;return tuple(0 if s==1 else t for s,t in zip(shape,idx[-len(shape):]))
            a,b=[leaf(k,ix_for(k)) for k in par]
            value={'multiply':lambda a,b:a*b,'add':lambda a,b:a+b,'subtract':lambda a,b:a-b}[op](a['value'],b['value'])
            return {'formula':op,'value':value,'operands':[a,b]}
        if op in ('mean_last','max_last'):
            operands=[leaf(j,idx+(k,)) for k in range(vv[j].shape[-1])]
            vals=[a['value'] for a in operands];value=math.fsum(vals)/len(vals) if op=='mean_last' else max(vals)
            return {'formula':op,'value':value,'operands':operands}
        if op=='legal_adv_mean':
            operands=[leaf(j,(idx[0],k+1)) for k in at['legal']]
            return {'formula':op,'value':math.fsum(a['value'] for a in operands)/len(operands),'operands':operands}
        if op=='select':
            a=leaf(j,(idx[0],at['column']))
            return {'formula':op,'value':a['value'],'operands':[a]}
        if op=='flatten':
            a=leaf(j,(idx[0],*np.unravel_index(idx[1],vv[j].shape[1:])))
            return {'formula':op,'value':a['value'],'operands':[a]}
        if op=='unsqueeze_last':
            a=leaf(j,idx[:-1]);return {'formula':op,'value':a['value'],'operands':[a]}
        a=leaf(j,idx);v=a['value']
        if op=='softplus':value=v if v>20 else max(v,0)+math.log1p(math.exp(-abs(v)))
        elif op=='tanh':value=math.tanh(v)
        elif op=='sigmoid':value=1/(1+math.exp(-v)) if v>=0 else math.exp(v)/(1+math.exp(v))
        else:raise ValueError(op)
        return {'formula':op,'value':value,'operands':[a]}
    def ancestors(self,roots):
        seen=set();todo=list(roots)
        while todo:
            i=todo.pop()
            if i in seen:continue
            seen.add(i);todo.extend(self.nodes[i]['parents'])
        return seen
def trace(brain,head,x,mask,q):
    g=Graph(brain,head);i=g.put('input',[],x.double())
    cuts=[i]
    for mod in list(brain.encoder.net)+[brain.actv]:
        i=g.mod(mod,i);cuts.append(i)
    original=f.replay(brain,x.double(),True)
    cuterr=max(float((g.val[k]-a).abs().max()) for k,a in zip(cuts,original))
    f.require(cuterr<=1e-8,'all cuts reproduce actual model')
    h=g.mod(head.net,i)
    legal=np.flatnonzero(mask).tolist();a,b=sorted(legal,key=lambda k:q[k],reverse=True)[:2]
    v=g.unary('select',h,lambda x:x[:,0:1],column=0)
    mean=g.unary('legal_adv_mean',h,lambda x:x[:,[k+1 for k in legal]].mean(-1,keepdim=True),legal=legal)
    roots={'V':v}
    for label,k in [('top_Q',a),('runnerup_Q',b)]:
        adv=g.unary('select',h,lambda x,k=k:x[:,k+1:k+2],column=k+1)
        roots[label]=g.binary('subtract',g.binary('add',v,adv,torch.add),mean,torch.sub)
    roots['top_gap']=g.binary('subtract',roots['top_Q'],roots['runnerup_Q'],torch.sub)
    direct=head(brain(x.double().clone()),torch.tensor(mask)[None])[0]
    expected={'V':float(head.net(brain(x.double().clone()))[0,0]),'top_Q':float(direct[a]),'runnerup_Q':float(direct[b]),'top_gap':float(direct[a]-direct[b])}
    err=max(abs(float(g.val[i][0,0])-expected[k]) for k,i in roots.items())
    f.require(err<=1e-8 and float(np.abs(direct.numpy()[mask]-q[mask]).max())<=1e-4,'head parity')
    reachable=g.ancestors(roots.values())
    f.require(reachable==set(range(len(g.nodes))),'all actual graph nodes reachable from output')
    maxlocal=0.;checks=0;counts={}
    for n in g.nodes:
        k=n['id'];shape=n['shape'];counts[n['op']]=counts.get(n['op'],0)+1
        positions=sorted(set([0,math.prod(shape)//2,math.prod(shape)-1]))
        for p in positions:
            idx=tuple(map(int,np.unravel_index(p,shape)));e=g.cell(k,idx)
            maxlocal=max(maxlocal,abs(e['value']-float(g.val[k][idx])));checks+=1
    f.require(maxlocal<=1e-8,'scalar local formula parity')
    f.require(counts['multiply']==203 and counts['sigmoid']==40 and counts['linear']==162 and counts['max_last']==40,'full actual gate graph coverage')
    # The user can follow each operand's node/index recursively, without a
    # chosen contribution split. Save sample scalar formulas for every node.
    examples={str(n['id']):g.cell(n['id'],tuple(0 for _ in n['shape'])) for n in g.nodes}
    return g,{'actions':[a,b],'roots':roots,'actual':expected,'node_count':len(g.nodes),'reachable_count':len(reachable),'operator_counts':counts,'max_cut_error':cuterr,'max_head_error':err,'scalar_checks':checks,'max_scalar_error':maxlocal},examples
def main():
    brain,head=f.load()
    scenes=json.loads(Path(sys.argv[1]).read_text())
    names,data,parity=f.test_replay(brain,head,scenes)
    brain.double();head.double()
    registry=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())
    keys=sorted(data);normal=[k for k in keys if k.startswith('round-')];other=[k for k in keys if not k.startswith('round-')]
    chosen=[normal[i] for i in np.linspace(0,len(normal)-1,12,dtype=int)]+other
    reports=[]
    for k in chosen:
        x,m,q=data[k];g,r,examples=trace(brain,head,x,m,q);r['scene']=k;reports.append(r)
        print('S42_GRAPH_SINGLE '+json.dumps(r,allow_nan=False),flush=True)
        if k in (chosen[0],'chi-red-five'):
            stem='s42-graph-'+('discard' if k==chosen[0] else 'call')
            # Exact actual tensor values for synthetic examples, not weights;
            # parameter keys resolve against the pinned original checkpoint.
            np.savez_compressed(stem+'.npz',**{str(i):v.numpy() for i,v in enumerate(g.val)})
            Path(stem+'.json').write_text(json.dumps({'report':r,'nodes':g.nodes,'input_channel_registry':registry,'scalar_examples':examples},allow_nan=False))
    result={'schema':'s42-exact-operator-dag-v1','scope':'16 fictional single-state traces. Actual operator DAG and scalar formulas preserve multiplication and max without allocating joint influence. Sample 3 cells per node; complete tensor graph checked against original stage outputs. All source input channels accessible by coordinates. Parameter keys refer to pinned checkpoint. No causal or semantic contribution claims. No real data.','parity':parity,'rows':reports,'count':len(reports),'max_scalar_error':max(r['max_scalar_error'] for r in reports),'max_head_error':max(r['max_head_error'] for r in reports),'scalar_checks':sum(r['scalar_checks'] for r in reports)}
    Path('s42-exact-graph-report.json').write_text(json.dumps(result,allow_nan=False))
    print('S42_GRAPH_COMPLETE '+json.dumps({k:result[k] for k in ('count','max_scalar_error','max_head_error','scalar_checks')}),flush=True)
if __name__=='__main__':main()
