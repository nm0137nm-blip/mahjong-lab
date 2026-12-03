"""All original V and A rows, traced through the same verified source-to-head DAG.
No fitting, alternate input, or allocation of nonlinear products.
For each target Y, the exact factorization is
Y(X)=sum_g <C_g(X), X_g> + O(X) + b.
C and O retain all actual gate functions and their source dependencies.
Group terms are conditional algebraic terms, NOT independent causal effects,
variance explained, or a uniquely attributable share of Y.
Six existing fictional decisions from the same round, no new games.
"""
import hashlib,io,json,math,sys,zipfile
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
from libriichi.state import PlayerState
ARCHIVE_SHA='ba92360960f0b1af778326dfd7939be89579aa5a2831f92de961ff7d015f860b'
CKPT_SHA='e5f6955b6f19007fd65315e53291b36994493046bc118b991b959e9dc596d660'
ACT=[f'{n}{s}' for s in 'mps' for n in range(1,10)]+list('ESWNPFC')+['5mr','5pr','5sr','reach','chi_low','chi_mid','chi_high','pon','kan','agari','ryukyoku','pass']
D=torch.float64

def load_params(checkpoint,nodes):
    assert hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest()==CKPT_SHA
    ck=torch.load(checkpoint,map_location='cpu',weights_only=True)
    need={'brain':set(),'head':set()}
    for n in nodes:
        at=n['attrs']
        if 'param' not in at:continue
        prefix,key=at['param'].split('.',1)
        suffix=['weight','bias','running_mean','running_var'] if n['op']=='batchnorm' else ['weight']+(['bias'] if at['bias'] else [])
        need[prefix].update(key+'.'+k for k in suffix)
    params={}
    for prefix,preferred in [('brain',('brain','mortal')),('head',('dqn',))]:
        matches=[k for k in preferred if isinstance(ck.get(k),dict) and need[prefix]<=set(ck[k])]
        if not matches:matches=[k for k,v in ck.items() if isinstance(v,dict) and need[prefix]<=set(v)]
        assert len(matches)==1
        params.update({prefix+'.'+k:v.to(D) for k,v in ck[matches[0]].items() if k in need[prefix]})
    return params

def replay(e):
    p=PlayerState(e['state']['player_id'])
    for ev in e['events']:
        action=p.update(json.dumps(ev))
    assert bool(action.can_act)
    o,m=p.encode_obs(4,False)
    x=np.asarray(o,np.float32);mask=np.asarray(m,bool)
    assert x.shape==(1012,34) and mask.shape==(46,)
    return torch.tensor(x[None],dtype=D),mask

def forward(nodes,X,P):
    vals=[X]
    for n in nodes[1:]:
        op=n['op'];at=n['attrs'];p=n['parents'];x=vals[p[0]];key=at.get('param')
        if op=='conv1d':v=F.conv1d(x,P[key+'.weight'],P[key+'.bias'] if at['bias'] else None,stride=at['stride'],padding=at['pad'],dilation=at['dilation'])
        elif op=='batchnorm':v=F.batch_norm(x,P[key+'.running_mean'],P[key+'.running_var'],P[key+'.weight'],P[key+'.bias'],False,0.,at['eps'])
        elif op=='linear':v=F.linear(x,P[key+'.weight'],P[key+'.bias'] if at['bias'] else None)
        elif op=='softplus':v=F.softplus(x)
        elif op=='tanh':v=torch.tanh(x)
        elif op=='sigmoid':v=torch.sigmoid(x)
        elif op=='multiply':v=x*vals[p[1]]
        elif op=='add':v=x+vals[p[1]]
        elif op=='subtract':v=x-vals[p[1]]
        elif op=='mean_last':v=x.mean(-1)
        elif op=='max_last':v=x.amax(-1)
        elif op=='unsqueeze_last':v=x.unsqueeze(-1)
        elif op=='flatten':v=x.flatten(1)
        elif op=='select':v=x[:,at['column']:at['column']+1]
        elif op=='legal_adv_mean':v=x[:,[i+1 for i in at['legal']]].mean(-1,keepdim=True)
        else:raise AssertionError(op)
        assert list(v.shape)==n['shape'] and torch.isfinite(v).all()
        vals.append(v)
    return vals

def factor(nodes,v,P,latent,W):
    """Each row is a separate exact backward algebraic expression.
    The second operand of every multiplication remains gate(X), with its
    full original DAG; do not assign its product to the gate or carrier
    as a separate causal share.
    """
    R=W.shape[0];coeff={latent:W};offsets=[];steps=[];gates=[];worst=0.
    def add(i,c):
        assert c.shape==(R,*v[i].shape[1:])
        coeff[i]=coeff[i]+c if i in coeff else c
    def inner(c,x):
        return (c*x).reshape(R,-1).sum(-1)
    for i in range(latent,0,-1):
        if i not in coeff:continue
        c=coeff.pop(i);n=nodes[i];op=n['op'];p=n['parents'];at=n['attrs'];x=v[p[0]];key=at.get('param')
        local=torch.zeros(R,dtype=D);new=[];gate=None
        if op=='multiply':
            assert nodes[p[1]]['op'] in ('tanh','unsqueeze_last')
            new=[(p[0],c*v[p[1]])];gate=p[1];gates.append(gate)
        elif op=='add':new=[(p[0],c),(p[1],c)]
        elif op=='flatten':new=[(p[0],c.reshape(R,*x.shape[1:]))]
        elif op=='linear':
            new=[(p[0],c@P[key+'.weight'])]
            if at['bias']:local=inner(c,P[key+'.bias'])
        elif op=='batchnorm':
            scale=P[key+'.weight']/torch.sqrt(P[key+'.running_var']+at['eps'])
            shift=P[key+'.bias']-P[key+'.running_mean']*scale
            if x.ndim==3:scale=scale[None,:,None];shift=shift[None,:,None]
            else:scale=scale[None,:];shift=shift[None,:]
            new=[(p[0],c*scale)];local=inner(c,shift)
        elif op=='conv1d':
            wt=P[key+'.weight'];stride=at['stride'];pad=at['pad'];dil=at['dilation']
            base=(c.shape[-1]-1)*stride-2*pad+dil*(wt.shape[-1]-1)+1
            new=[(p[0],F.conv_transpose1d(c,wt,stride=stride,padding=pad,output_padding=x.shape[-1]-base,dilation=dil))]
            if at['bias']:local=inner(c,P[key+'.bias'][None,:,None])
        else:raise AssertionError((i,op))
        expected=inner(c,v[i])
        actual=local.clone()
        for j,d in new:actual+=inner(d,v[j])
        err=float((expected-actual).abs().max());worst=max(worst,err)
        assert err<=1e-8,(i,op,err)
        for j,d in new:add(j,d)
        if 'param' in at and (op=='batchnorm' or at.get('bias')):offsets.append((i,local.numpy()))
        steps.append({'node':i,'op':op,'coefficient_parents':[j for j,d in new],'gate_expression_node':gate})
    assert set(coeff)=={0}
    covered=set();todo=[latent]+gates
    while todo:
        i=todo.pop()
        if i in covered:continue
        covered.add(i);todo+=nodes[i]['parents']
    # Actual coefficient paths plus retained gate-expression ancestors.
    carriers={latent,0,*[x['node'] for x in steps]};anc=set(carriers);todo=list(gates)
    while todo:
        i=todo.pop()
        if i in anc and i not in carriers:continue
        # use a separate gate visited set below to avoid skipping shared carrier parents
        break
    gate_anc=set();todo=list(gates)
    while todo:
        i=todo.pop()
        if i in gate_anc:continue
        gate_anc.add(i);todo+=nodes[i]['parents']
    assert carriers|gate_anc==covered==set(range(latent+1))
    O=np.stack([x[1] for x in offsets],axis=1)
    return coeff[0].numpy(),O,[x[0] for x in offsets],steps,gates,worst,len(covered)

def group_name(r):
    # Split only labels with unambiguous source semantics; preserve original
    # encoder grouping elsewhere. Derived inputs overlap underlying raw facts.
    i=r['channel']
    if 7<=i<=14:return 'scores'
    if 15<=i<=18:return 'rank'
    if 19<=i<=22 or i==27:return 'round'
    if i==23:return 'honba'
    if i==24:return 'kyotaku'
    if i in (25,26):return 'winds'
    if i==717:return 'remaining_draws'
    if 862<=i<=868:return 'shanten'
    if i==860:return 'waits'
    if i==869:return 'own_riichi'
    return r['group']

def main(archive,checkpoint):
    torch.set_num_threads(2)
    raw=Path(archive).read_bytes();assert hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rep=json.loads(z.read('s42-integrated-report.json'))
        saved=np.load(io.BytesIO(z.read('s42-integrated-example.npz')),allow_pickle=False)
    examples=rep['examples'];assert len(examples)==6
    P=load_params(checkpoint,examples[0]['nodes'])
    registry=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows']
    assert [r['channel'] for r in registry]==list(range(1012))
    groups={}
    for r in registry:groups.setdefault(group_name(r),[]).append(r['channel'])
    assert sorted(i for ix in groups.values() for i in ix)==list(range(1012))
    groupkeys=list(groups)
    records=[];arrays={};maxerr=0.;maxlocal=0.;maxforward=0.;nraw=0;nderived=0
    for ei,e in enumerate(examples):
        nodes=e['nodes'];g=e['graph'];X,mask=replay(e)
        h=nodes[nodes[g['roots']['V']]['parents'][0]];hn=h['id'];latent=h['parents'][0]
        assert h['op']=='linear' and nodes[latent]['shape']==[1,1024]
        vals=forward(nodes,X,P)
        actual=np.array([float(vals[i][0,0]) for i in g['roots'].values()])
        recorded=np.array(list(g['actual'].values()))
        # dict order of roots and recorded is checked by names, not assumed.
        ferr=max(abs(float(vals[i][0,0])-g['actual'][k]) for k,i in g['roots'].items())
        maxforward=max(maxforward,ferr);assert ferr<=1e-8,(ei,ferr)
        if ei==0:
            assert np.array_equal(X.numpy(),saved['0'])
            err=max(float(np.max(np.abs(v.numpy()-saved[str(i)]))) for i,v in enumerate(vals))
            assert err<=1e-8;maxforward=max(maxforward,err)
        legal=np.flatnonzero(mask).tolist()
        assert nodes[nodes[g['roots']['top_Q']]['parents'][1]]['attrs']['legal']==legal
        W=P[h['attrs']['param']+'.weight'];B=P[h['attrs']['param']+'.bias']
        assert W.shape==(47,1024) and B.shape==(47,)
        logits=vals[hn].numpy()[0];assert len(logits)==47
        Cs=[];Os=[];maxloc=0.
        for start in range(0,47,8):
            c,o,offset_nodes,steps,gates,err,covered=factor(nodes,vals,P,latent,W[start:start+8])
            Cs.append(c);Os.append(o);maxloc=max(maxloc,err)
        C=np.concatenate(Cs);O=np.concatenate(Os);x=X.numpy()[0];bias=B.numpy()
        assert C.shape==(47,1012,34)
        prod=C*x
        S=np.stack([prod[:,ix,:].sum((1,2)) for ix in groups.values()],axis=1)
        absS=np.stack([np.abs(prod[:,ix,:]).sum((1,2)) for ix in groups.values()],axis=1)
        offset=O.sum(1)
        close=S.sum(1)+offset+bias-logits
        assert np.max(np.abs(close))<=1e-8
        # Legal centered A and Q are exact linear combinations of the same
        # original rows, including the mask-dependent average and offsets.
        T=np.zeros((2*len(legal)+1,47))
        T[0,0]=1
        labels=['V']
        for k,a in enumerate(legal):
            T[1+k,a+1]=1;T[1+k,np.array(legal)+1]-=1/len(legal)
            T[1+len(legal)+k]=T[1+k];T[1+len(legal)+k,0]=1
        labels+=['centered_A:'+ACT[a] for a in legal]+['Q:'+ACT[a] for a in legal]
        av=logits[1:];mean=float(av[legal].mean())
        q=np.array([logits[0]+av[a]-mean for a in legal])
        dactual=np.r_[logits[0],av[legal]-mean,q]
        DS=T@S;DO=T@offset;DB=T@bias
        dclose=DS.sum(1)+DO+DB-dactual
        assert np.max(np.abs(dclose))<=1e-8 and np.max(np.abs(T@logits-dactual))<=1e-8
        assert abs(float((av[g['actions'][0]]-av[g['actions'][1]])-g['actual']['top_gap']))<=1e-8
        a,b=g['actions']
        gapS=S[a+1]-S[b+1];gapO=offset[a+1]-offset[b+1];gapB=bias[a+1]-bias[b+1]
        assert abs(gapS.sum()+gapO+gapB-g['actual']['top_gap'])<=1e-8
        mx=max(float(np.max(np.abs(close))),float(np.max(np.abs(dclose))))
        maxerr=max(maxerr,mx);maxlocal=max(maxlocal,maxloc);nraw+=47;nderived+=2*len(legal)
        def row(label,actual,sg,off,bi):
            return {'target':label,'actual':float(actual),'group_terms':dict(zip(groupkeys,map(float,sg))),'gate_dependent_layer_offset':float(off),'head_bias':float(bi),'reconstructed':float(sg.sum()+off+bi)}
        rawrows=[row(n,v,sg,off,bi) for n,v,sg,off,bi in zip(['V']+['raw_A:'+a for a in ACT],logits,S,offset,bias)]
        for r,ab in zip(rawrows,absS):r['group_absolute_term_sum']=dict(zip(groupkeys,map(float,ab)))
        derived=[row(n,v,sg,off,bi) for n,v,sg,off,bi in zip(labels,dactual,DS,DO,DB)]
        gap=row('gap:'+ACT[a]+'-'+ACT[b],g['actual']['top_gap'],gapS,gapO,gapB)
        # Values and algebraic coefficients are stored separately; the shared
        # original gate DAG and exact weight references define their dependence.
        arrays[f'X_{ei}']=x;arrays[f'C_{ei}']=C;arrays[f'offsets_{ei}']=O;arrays[f'head_bias_{ei}']=bias;arrays[f'raw_head_{ei}']=logits
        rec={'scene':e['scene'],'index':e['index'],'seat':e['seat'] if 'seat' in e else e['state']['player_id'],'legal_actions':[ACT[i] for i in legal],'raw_rows':rawrows,'derived_rows':derived,'gap':gap,'raw_closure':float(np.max(np.abs(close))),'derived_closure':float(np.max(np.abs(dclose))),'max_local_error':maxloc,'forward_error':ferr,'covered_prehead_nodes':covered,'gate_references':len(gates),'original_nodes':nodes,'coefficient_steps':steps,'gate_expression_nodes':gates,'offset_nodes':offset_nodes,'source_events':e['events'],'state':e['state'],'sp_input':e.get('sp_input'),'sp_output':e.get('sp_output'),'fallback':e.get('fallback')}
        records.append(rec)
        brief={'index':e['index'],'scene':e['scene'],'legal_actions':len(legal),'V':rawrows[0],'top_raw_A':rawrows[a+1],'second_raw_A':rawrows[b+1],'top_centered_A':derived[1+legal.index(a)],'second_centered_A':derived[1+legal.index(b)],'gap':gap,'max_closure':mx,'max_local_error':maxloc,'covered':covered}
        print('S42_VA_SOURCE_CASE '+json.dumps(brief,allow_nan=False),flush=True)
    np.savez_compressed('s42-va-source-coefficients.npz',**arrays)
    result={'scope':'Six existing fictional decisions from one round; all 47 original head rows per case, all legal centered A/Q. Exact conditional algebra, not causal attribution or population explained variance. Encoded group terms share dependencies via actual gates and derived state; no allocation of interactions. Original weight/archive hashes verified. No new self-play or private data.','formula':'Y(X)=sum_g <C_g(X),X_g>+O(X)+b; C and O retain original nonlinear gate-expression DAG. Centered A and Q are derived with actual legal mask.','groups':groups,'registry':registry,'cases':records,'summary':{'cases':len(records),'raw_targets':nraw,'derived_legal_targets':nderived,'groups':len(groups),'max_closure':maxerr,'max_local_error':maxlocal,'max_forward_error':maxforward}}
    Path('s42-va-source-report.json').write_text(json.dumps(result,allow_nan=False))
    print('S42_VA_SOURCE_COMPLETE '+json.dumps(result['summary']),flush=True)
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
