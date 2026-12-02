"""Reconcile all benchmark block metrics; no fitting or row-level data."""
import pathlib,json,collections,math
from compute_6990_plan import make
V=('frequency','ridge40','ridge637','logit40','logit637','two_stage40','two_stage637','lightgbm40','lightgbm637','lightgbm_two_stage40','lightgbm_two_stage637')
TOTAL={'matches':6990,'decisions':3205698,'ordinary':35435373,'reach':230946}
REG='e49ea2c2fef6996d37fbe82f42bf06f7fd14a56a7a0b1257af7aae26d3acaebc'
def req(b,m):
 if not b:raise ValueError(m)
def merge(d,s):
 for k,v in s.items():
  if isinstance(v,dict):merge(d.setdefault(k,{}),v)
  else:
   req(isinstance(v,(float,int)) and math.isfinite(v),'invalid aggregate value')
   d[k]=d.get(k,0)+v
def main():
 plan={b['block']:b for b in make()}
 files=sorted(pathlib.Path('/tmp/benchmark-blocks').glob('*/metrics.json'))
 req(len(files)==48,'missing blocks')
 totals=collections.Counter();counts=[[0,0] for _ in range(5)];seen=set()
 sums={k:{} for k in V};turns={k:{} for k in V};cal={k:{t:[[0,0.,0.] for _ in range(10)] for t in ('immediate_bins','fourth_bins')} for k in V}
 for p in files:
  req(p.stat().st_size<=2*1024*1024,'file limit')
  d=json.loads(p.read_text());b=d['block'];req(b in plan and b not in seen,'duplicate/unexpected block');seen.add(b)
  q=plan[b]
  req(d['schema']=='benchmark6990-local-oof-v1' and d['registry']==REG and d['namespace']==q['namespace'] and d['identityDigest']==q['identityDigest'],'identity')
  req(d['counts']['matches']==q['matches'] and set(d['variants'])==set(V),'coverage')
  totals.update(d['counts']);fc=d['fold_counts']
  req(len(fc)==5 and sum(a[0] for a in fc)==q['matches'] and sum(a[1] for a in fc)==d['counts']['decisions'],'fold totals')
  for f,(ng,n) in enumerate(fc):
   req(ng>=10 and n>=1000,'fold support');counts[f][0]+=ng;counts[f][1]+=n
  for name,rows in d['variants'].items():
   req(len(rows)==5,'fold count')
   for f,r in enumerate(rows):
    req(r['rows']==fc[f][1],'matched held-out rows')
    prob=not name.startswith('ridge')
    req(('outcome'in r)==prob and ('immediate'in r)==prob and ('rank'in r)==prob,'metric schema')
    merge(sums[name],{k:v for k,v in r.items() if k not in ('turns','immediate_bins','fourth_bins')})
    for t in r['turns']:
     key=int(t['turn']);req(t['rows']>=200,'turn support')
     merge(turns[name].setdefault(key,{}),{k:v for k,v in t.items() if k!='turn'})
    if prob:
     for k in cal[name]:
      req(len(r[k])==10,'bin count')
      for j,v in enumerate(r[k]):
       if v is None:continue
       req(len(v)==3 and v[0]>=200 and 0<=v[1]<=v[0] and 0<=v[2]<=v[0]+1e-7,'bin support')
       for i in range(3):cal[name][k][j][i]+=v[i]
 req(seen==set(plan) and dict(totals)==TOTAL and [c[0] for c in counts]==[1398]*5 and sum(c[1] for c in counts)==TOTAL['decisions'],'full frozen coverage')
 def report(r):
  n=r['rows'];z={'rows':n,'ev_rmse':math.sqrt(r['ev']['sse']/n),'ev_bias':r['ev']['sum_error']/n}
  for key in ('outcome','immediate','rank'):
   if key in r:
    z[key+'_logloss']=r[key]['logloss_sum']/n
    z[key+'_brier']=r[key]['brier_sum']/n/(2 if key=='immediate' else 1)
  if 'fourth'in r:z['fourth_brier']=r['fourth']['sse']/n
  return z
 results={}
 for k,r in sums.items():
  req(r['rows']==TOTAL['decisions'],'model denominator')
  results[k]={'overall':report(r),'exact_turn_supported_cells':{str(t):report(v) for t,v in sorted(turns[k].items())},'calibration_supported_cells':cal[k] if 'outcome'in r else None}
  print('BENCH6990 MODEL '+json.dumps({'model':k,**results[k]['overall']},sort_keys=True))
 out=pathlib.Path('benchmark-final');out.mkdir(exist_ok=False)
 z={'schema':'benchmark6990-block-local-oof-v1','counts':TOTAL,'fold_counts':counts,'models':results,'scope':'Evaluation covers all 6990 matches, training is local to each 100-147-match block (roughly 80-120 training games); NOT global 6990 training or comparable directly to globally trained ridge. Fixed hyperparameters; turn/bin summaries suppress unsupported local cells; no causal, Y08 or independent semantic certification.'}
 (out/'report.json').write_text(json.dumps(z,sort_keys=True,indent=2,allow_nan=False))
 print('BENCH6990 COVERAGE_PASS '+json.dumps({'counts':TOTAL,'variants':len(results),'scope':z['scope']}))
if __name__=='__main__':main()
