"""End-to-end original observable-event-to-Q audit on fictional legal rounds.
Keep exact parity results, and admit ONLY the preidentified 1-ULP decay
rounding discrepancy after independently checking the original formula.
No changed production model, no fitted policy or allocation.
"""
import importlib.util,json,math,sys
from pathlib import Path
import numpy as np
import torch
import onnxruntime as ort
def load(name):
    p=Path(__file__).with_name(name+'.py')
    spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
rich=load('s42-rich-encoder');graph=load('s42-exact-graph');f=graph.f
ALLOWED={131,324,325,326,519,520,521,714,715}
def main(path):
    try:rich.verify(path)
    except SystemExit as e:assert e.code==1
    rep=json.loads(Path('s42-rich-encoder-report.json').read_text())
    n=rep['decisions'];assert n==1679 and rep['raw_pass']==rep['encoder_pass']==n and not rep['errors']
    assert rep['native_wasm_mask_diffs']==0
    native=np.memmap('/tmp/s42-rich-native.bin',dtype=np.uint8,mode='r').reshape(-1,rich.WIDTH)
    wasm=np.memmap('/tmp/s42-rich-obs.bin',dtype=np.uint8,mode='r').reshape(-1,rich.WIDTH)
    assert len(native)==len(wasm)==n
    # Both sides must be within one binary32 ULP of the original exponential
    # for a possible integral river age, and mutually one ULP apart.
    F=np.float32
    vals={int(F(math.exp(float(F(-.2)*F(age)))).view(np.uint32)) for age in range(71)}
    maxulp=0;diffcells=0;channels=set()
    for a,b in zip(native,wasm):
        a=a[:1012*34*4].view('<f4').reshape(1012,34);b=b[:1012*34*4].view('<f4').reshape(1012,34)
        ch,t=np.where(a!=b)
        for i,j in zip(ch,t):
            u=int(a[i,j].view(np.uint32));v=int(b[i,j].view(np.uint32))
            assert int(i) in ALLOWED and a[i,j]>0 and b[i,j]>0 and abs(u-v)==1
            assert any(abs(u-w)<=1 and abs(v-w)<=1 for w in vals)
            maxulp=max(maxulp,abs(u-v));diffcells+=1;channels.add(int(i))
    assert diffcells==rep['native_wasm_differing_cells']
    brain,head=f.load()
    opts=ort.SessionOptions();opts.intra_op_num_threads=2
    opts.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    import os
    sess=ort.InferenceSession(os.environ['S42_ONNX'],sess_options=opts,providers=['CPUExecutionProvider'])
    errs={'native_vs_wasm_same_model':0.,'native_vs_deployed_onnx':0.,'wasm_vs_deployed_onnx':0.}
    disagree={k:0 for k in errs};legal=0;allq=[]
    with torch.no_grad():
        for k in range(0,n,16):
            a=np.array(native[k:k+16,:1012*34*4]).view('<f4').reshape(-1,1012,34)
            b=np.array(wasm[k:k+16,:1012*34*4]).view('<f4').reshape(-1,1012,34)
            m=np.array(native[k:k+16,-46:],dtype=bool)
            assert np.array_equal(m,wasm[k:k+16,-46:].astype(bool))
            qa=head(brain(torch.tensor(a)),torch.tensor(m)).numpy()
            qb=head(brain(torch.tensor(b)),torch.tensor(m)).numpy()
            qo=sess.run(['q'],{'obs':b,'mask':m})[0]
            assert all(np.isneginf(q[~m]).all() and np.isfinite(q[m]).all() for q in (qa,qb,qo))
            for label,u,v in zip(errs,(qa,qa,qb),(qb,qo,qo)):
                errs[label]=max(errs[label],float(np.abs(u[m]-v[m]).max()))
                disagree[label]+=int(np.count_nonzero(u.argmax(1)!=v.argmax(1)))
            legal+=int(m.sum());allq.extend(qa)
    assert max(errs.values())<=1e-4 and not any(disagree.values()),(errs,disagree)
    # Connect actual raw events and independently reconstructed observations
    # to the original graph for deterministic middle/late examples.
    scenes=json.loads(Path(path).read_text());lookup={s['name']:s for s in scenes}
    brain.double();head.double();examples=[]
    for e in rep['examples']:
        sc=lookup[e['scene']];d=next(v for v in sc['selected'] if v['eventIndex']==len(e['events'])-1);k=d['index']
        m=np.array(native[k,-46:],dtype=bool)
        if m.sum()<2:continue
        o=np.array(native[k,:1012*34*4]).view('<f4').reshape(1,1012,34)
        rec,rm=rich.encode(e['state'],e['sp_output'],e['fallback'])
        assert np.allclose(rec,o[0],rtol=0,atol=2e-6) and np.array_equal(rm,m)
        g,r,_=graph.trace(brain,head,torch.tensor(o),m,allq[k])
        examples.append({'index':k,'scene':e['scene'],'events':e['events'],'state':e['state'],'sp_input':e['sp_input'],'sp_output':e['sp_output'],'fallback':e['fallback'],'graph':r,'nodes':g.nodes})
        if len(examples)==1:
            np.savez_compressed('s42-integrated-example.npz',**{str(i):v.numpy() for i,v in enumerate(g.val)})
    assert examples
    result={'scope':'1679 masked fictional decisions. Exact bit parity retained as separate statistic. Only preidentified exp rounding exception allowed, one ULP. Actual Q and argmax comparison across original checkpoint native/WASM observations and deployed ONNX. Selected raw-event/state/encoder/graph connections. Derived legal predicates and all SP branches not independently reconstructed; no unique semantic attribution.','decisions':n,'legal_q':legal,'native_wasm_exact_decisions':rep['native_wasm_exact_decisions'],'decay_rounding_cells':diffcells,'rounding_channels':sorted(channels),'max_ulp':maxulp,'max_q_errors':errs,'argmax_disagreements':disagree,'integrated_examples':len(examples),'examples':examples}
    Path('s42-integrated-report.json').write_text(json.dumps(result,allow_nan=False))
    print('S42_INTEGRATED_COMPLETE '+json.dumps({k:v for k,v in result.items() if k not in ('scope','examples')}),flush=True)
if __name__=='__main__':main(sys.argv[1])
