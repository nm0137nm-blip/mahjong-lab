"""Exact algebraic factorization of the real 4s/7s contrast.
Use the saved operator DAG and original weights. Preserve gate dependencies as
references to the actual original graph; coefficients and offsets are FUNCTIONS
of the observed input, not fixed semantic contributions or a linear surrogate.
No counterfactual inputs, fitted weights, or arbitrary allocation of products.
"""
import hashlib,io,json,math,sys,zipfile
from pathlib import Path
import numpy as np
import torch
from torch.nn import functional as F
ARCHIVE_SHA='ba92360960f0b1af778326dfd7939be89579aa5a2831f92de961ff7d015f860b'
CKPT_SHA='e5f6955b6f19007fd65315e53291b36994493046bc118b991b959e9dc596d660'
TILES=[f'{n}{s}' for s in 'mps' for n in range(1,10)]+list('ESWNPFC')+['5mr','5pr','5sr']
def tid(t):return TILES.index(t) if isinstance(t,str) else int(t)
def deaka(t):
    t=tid(t);return [4,13,22][t-34] if 34<=t<=36 else t
def main(archive,checkpoint):
    torch.set_num_threads(2)
    raw=Path(archive).read_bytes();assert hashlib.sha256(raw).hexdigest()==ARCHIVE_SHA
    assert hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest()==CKPT_SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rep=json.loads(z.read('s42-integrated-report.json'))
        arr=np.load(io.BytesIO(z.read('s42-integrated-example.npz')),allow_pickle=False)
    e=rep['examples'][0];g=e['graph'];nodes=e['nodes'];s=e['state'];a,b=g['actions']
    assert [a,b]==[21,24] and len(nodes)==1105
    vv=[torch.tensor(arr[str(i)],dtype=torch.float64) for i in range(len(nodes))]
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
        assert len(matches)==1,(prefix,matches)
        params.update({prefix+'.'+k:v.double() for k,v in ck[matches[0]].items() if k in need[prefix]})
    del ck
    hn=nodes[g['roots']['V']]['parents'][0];h=nodes[hn];latent=h['parents'][0]
    assert h['op']=='linear' and vv[latent].shape==(1,1024)
    W=params[h['attrs']['param']+'.weight'];B=params[h['attrs']['param']+'.bias']
    w=(W[a+1]-W[b+1])[None];bias=float(B[a+1]-B[b+1])
    target=g['actual']['top_gap']
    terms=(w*vv[latent]).numpy()[0]
    assert abs(math.fsum(terms)+bias-target)<=1e-10
    # Algebraic factorization: for original carrier * gate(X), keep gate(X)
    # in the coefficient expression. Its full computation is not deleted.
    # This is a product factorization, not a claim that only the carrier
    # matters, and not a split of the joint product into causal shares.
    coeff={latent:w};offsets=[];steps=[];gates=[];worst=0.
    def add(i,c):
        assert c.shape==vv[i].shape
        coeff[i]=coeff.get(i,torch.zeros_like(c))+c
    for i in range(latent,0,-1):
        if i not in coeff:continue
        c=coeff.pop(i);n=nodes[i];op=n['op'];p=n['parents'];at=n['attrs'];x=vv[p[0]];key=at.get('param')
        local=0.;new=[];gate=None
        if op=='multiply':
            # actual architecture records first operand as carrier, second as
            # Mish or attention gate, possibly broadcast. Gate graph retained.
            assert len(p)==2 and nodes[p[1]]['op'] in ('tanh','unsqueeze_last')
            new=[(p[0],c*vv[p[1]])];gate=p[1];gates.append(gate)
        elif op=='add':new=[(p[0],c),(p[1],c)]
        elif op=='flatten':new=[(p[0],c.reshape(x.shape))]
        elif op=='linear':
            wt=params[key+'.weight'];new=[(p[0],c@wt)]
            if at['bias']:local=float((c*params[key+'.bias']).sum())
        elif op=='batchnorm':
            scale=params[key+'.weight']/torch.sqrt(params[key+'.running_var']+at['eps'])
            shift=params[key+'.bias']-params[key+'.running_mean']*scale
            if x.ndim==3:scale=scale[None,:,None];shift=shift[None,:,None]
            else:scale=scale[None,:];shift=shift[None,:]
            new=[(p[0],c*scale)];local=float((c*shift).sum())
        elif op=='conv1d':
            wt=params[key+'.weight'];stride=at['stride'];pad=at['pad'];dil=at['dilation']
            base=(c.shape[-1]-1)*stride-2*pad+dil*(wt.shape[-1]-1)+1
            outpad=x.shape[-1]-base
            new=[(p[0],F.conv_transpose1d(c,wt,stride=stride,padding=pad,output_padding=outpad,dilation=dil))]
            if at['bias']:local=float((c*params[key+'.bias'][None,:,None]).sum())
        else:raise AssertionError((i,op))
        expected=float((c*vv[i]).sum())
        value=math.fsum([float((d*vv[j]).sum()) for j,d in new]+[local])
        err=abs(expected-value);worst=max(worst,err);assert err<=1e-8,(i,op,err)
        for j,d in new:add(j,d)
        if local!=0:offsets.append({'node':i,'value':local})
        steps.append({'node':i,'op':op,'coefficient_parents':[j for j,d in new],'gate_expression_node':gate,'offset':local,'local_error':err})
    assert set(coeff)=={0}
    C=coeff[0].numpy()[0];X=vv[0].numpy()[0];prod=C*X
    assert C.shape==X.shape==(1012,34)
    input_sum=math.fsum(prod.ravel());offset=math.fsum(r['value'] for r in offsets)
    reconstructed=math.fsum([bias,offset,input_sum]);assert abs(reconstructed-target)<=1e-8
    # Every coefficient retains all of its actual gate dependencies by node ID.
    # Verify that the union of the carrier trace and the gate expressions
    # reaches all preceding original graph nodes; no nonlinear path discarded.
    covered={0,latent};todo=[v for step in steps for v in step['coefficient_parents']]+gates
    while todo:
        i=todo.pop()
        if i in covered:continue
        covered.add(i);todo+=nodes[i]['parents']
    assert covered==set(range(latent+1)),(len(covered),latent+1)
    registry=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows']
    assert [r['channel'] for r in registry]==list(range(1012))
    order=np.argsort(-np.abs(terms),kind='stable')
    partial=[{'k':k,'signed_sum_with_bias':math.fsum([bias,*terms[order[:k]]]),'omitted_signed_sum':math.fsum(terms[order[k:]]),'omitted_absolute_sum':math.fsum(abs(terms[order[k:]]))} for k in (1,5,10,25,50,100,256,512,1024)]
    facts=[]
    for t in (a,b):
        tname=TILES[t];opponents=[]
        for j in range(1,4):
            river=s['kawa_overview'][j];records=[k['sutehai'] for k in s['kawa'][j] if k is not None]
            matches=[k+1 for k,v in enumerate(records) if deaka(v['tile'])==t]
            opponents.append({'relative_seat':j,'discarded_same_tile':bool(matches),'same_tile_discard_numbers':matches,'melds':[[TILES[tid(x)] for x in m] for m in s['fuuro'][j]],'riichi':s['riichi_accepted'][j]})
        facts.append({'tile':tname,'in_hand':s['tehai'][t],'seen_including_hand':s['tiles_seen'][t],'unseen':4-s['tiles_seen'][t],'opponents':opponents})
    # Expose the actual input values for the two tile columns, without
    # misrepresenting a column as an independent action-specific feature.
    columns=[{'channel':r['channel'],'label':r['label'],'group':r['group'],'4s':float(X[r['channel'],a]),'7s':float(X[r['channel'],b])} for r in registry if X[r['channel'],a]!=X[r['channel'],b]]
    result={'scope':'One previously audited fictional decision. Exact head contrast and algebraic input-conditioned factorization; gates are functions of the original graph and remain explicitly referenced. No unique semantic or causal attribution; coefficients are not globally constant. Actual source facts and differences in two input columns are descriptive, not proof of the reason for the action preference.','scene':e['scene'],'actions':[TILES[a],TILES[b]],'gap':target,'head_bias':bias,'head_absolute_term_sum':math.fsum(abs(terms)),'head_nonzero_terms':int(np.count_nonzero(terms)),'head_partial_sums':partial,'head_terms':[{'index':int(i),'activation':float(vv[latent][0,i]),'weight_difference':float(w[0,i]),'product':float(terms[i])} for i in order],'source_facts':facts,'differing_tile_columns':columns,'factorization':{'input_sum':input_sum,'layer_offset_sum':offset,'head_bias':bias,'total':reconstructed,'closure':reconstructed-target,'max_local_error':worst,'carrier_steps':len(steps),'gate_references':len(gates),'covered_original_nodes':len(covered),'all_prehead_nodes':latent+1,'steps':steps,'offsets':offsets,'coefficients':C.tolist(),'source_input_values':X.tolist(),'gate_nodes':gates,'registry':registry},'source_events':e['events'],'original_nodes':nodes}
    Path('s42-source-gap-formula.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False))
    print('S42_SOURCE_GAP_COMPLETE '+json.dumps({k:result[k] for k in ('scene','actions','gap','head_bias','head_absolute_term_sum','head_nonzero_terms','head_partial_sums','source_facts') }|{'differing_tile_channels':len(columns),'factorization':{k:v for k,v in result['factorization'].items() if k not in ('steps','offsets','coefficients','source_input_values','gate_nodes','registry')}},allow_nan=False),flush=True)
if __name__=='__main__':main(sys.argv[1],sys.argv[2])
