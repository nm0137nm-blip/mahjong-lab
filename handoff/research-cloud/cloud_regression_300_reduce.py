"""Pooled fold-moment feasibility. Exact ridge in fixed zero+missing encoding.
No individual rows; not equivalent to prior median/logistic/conditional models.
"""
import json,pathlib,hashlib,collections
import numpy as np
def req(b,msg):
 if not b:raise ValueError(msg)
def main():
 files=sorted(pathlib.Path('/tmp/fold-moments').glob('*/moments.json'))
 req(len(files)==3,'missing block')
 docs=[json.loads(f.read_text()) for f in files]
 req({d['block'] for d in docs}=={1,101,201},'block coverage')
 req(all(d['schema']=='cloud-fold-moments-basic-v1' and d['registry']=='e49ea2c2fef6996d37fbe82f42bf06f7fd14a56a7a0b1257af7aae26d3acaebc' and d['features']==docs[0]['features'] and len(d['features'])==40 for d in docs),'schema')
 N=81;K=8
 G=np.zeros((5,N,N));C=np.zeros((5,N,K));S=np.zeros((5,K));counts=np.zeros((5,2),int);tot=collections.Counter()
 for d in docs:
  req(d['counts']['matches']==100 and {f['fold'] for f in d['folds']}==set(range(5)) and len(d['folds'])==5,'block count')
  tot.update(d['counts'])
  for a in d['folds']:
   f=a['fold'];g=np.array(a['gram']);c=np.array(a['cross']);s=np.array(a['target_ss'])
   req(g.shape==(N,N) and c.shape==(N,K) and s.shape==(K,) and np.isfinite(g).all() and np.isfinite(c).all() and np.isfinite(s).all(),'moment shape')
   req(np.allclose(g,g.T,atol=1e-7) and g[0,0]==a['rows'] and a['matches']>=10 and a['rows']>=1000,'moment integrity')
   G[f]+=g;C[f]+=c;S[f]+=s;counts[f]+=[a['matches'],a['rows']]
 req(counts[:,0].sum()==300 and counts[:,1].sum()==tot['decisions'],'global coverage')
 errs=np.zeros(K);base=np.zeros(K);n=0
 for f in range(5):
  g=G.sum(0)-G[f];c=C.sum(0)-C[f];nr=g[0,0]
  mu=g[0,1:]/nr;var=np.maximum(0,np.diag(g)[1:]/nr-mu**2);sd=np.sqrt(var);sd[sd<1e-10]=1
  # Z @ T centers and scales using training-fold moments only.
  T=np.zeros((N,N));T[0,0]=1;T[0,1:]=-mu/sd;T[1:,1:]=np.diag(1/sd)
  pen=np.eye(N)*100;pen[0,0]=0
  b=T@np.linalg.solve(T.T@g@T+pen,T.T@c)
  b0=np.zeros_like(b);b0[0]=c[0]/nr
  for beta,dest in [(b,errs),(b0,base)]:
   se=S[f]-2*np.sum(beta*C[f],axis=0)+np.sum(beta*(G[f]@beta),axis=0)
   req(np.all(se>=-1e-5),'negative squared error');dest+=np.maximum(se,0)
  n+=counts[f,1]
  print('POOLED_FOLD_PASS '+json.dumps({'fold':f,'test_matches':int(counts[f,0]),'test_rows':int(counts[f,1])}),flush=True)
 def result(a):return {'direct_ev_rmse':float(np.sqrt(a[0]/n)),'multiclass_raw_score_mse_sum':float(a[1:6].sum()/n),'immediate_raw_score_mse':float(a[6]/n),'fourth_raw_score_mse':float(a[7]/n)}
 print('POOLED_300_PASS '+json.dumps({'counts':dict(tot),'fold_matches':counts[:,0].tolist(),'intercept':result(base),'ridge':result(errs),'scope':'exact pooled linear ridge moments; unbounded raw class scores, NOT calibrated probabilities or logistic, no full637 model or semantic certification'},sort_keys=True),flush=True)
if __name__=='__main__':main()
