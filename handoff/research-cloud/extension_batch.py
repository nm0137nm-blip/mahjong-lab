import json, pathlib, zipfile, hashlib, collections, sys, os, subprocess
import numpy as np, orjson
P=pathlib.Path('/tmp/mlab_feature_v3')
sys.path.insert(0,str(P))
sys.path.insert(0,'/mnt/data/mahjong_allseat_dev')
import extract_candidates as e
from timeline_v4 import task as timeline
from run_secondary_v4 import task as secondary
from allcandidate_v5 import task as structure
from candidate_secondary_fast_v5 import task as secondary_all
from candidate_public_v5 import task as public
from common_public_v5 import task as common
from candidate_roles_v5 import task as roles
from run_targets_exact import task as targets
from run_next_cache import task as next_selected
from selected_role_v5_batched import task as selected_score
from score_candidate_v6_run import task as score_all
from observed_outcome import task as observed
from audit_all_candidates_v6 import audit
def log(stage, d):
 print('CLOUD_STAGE '+stage+' '+json.dumps(d,default=int),flush=True)
def main():
 ids=json.loads(os.environ['SHARDS_JSON'])
 assert ids==sorted(set(ids)) and 1<=len(ids)<=32 and all(type(i) is int and 11<=i<=9030 for i in ids)
 first,last=ids[0],ids[-1]
 n=len(ids)
 ident=pathlib.Path('/tmp/cloud-identities/development-identities.json').read_bytes()
 assert hashlib.sha256(ident).hexdigest()=='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
 m=json.loads(ident);assert len(m['rows'])==6990
 expected={r['shard']:r for r in m['rows'] if r['namespace']=='extension'}
 assert len(expected)==6020 and set(ids)<=set(expected)
 assert {r['namespace'] for r in m['rows']}=={'initial','extension'}
 manifest_keys={('ext' if r['namespace']=='extension' else 'initial',r['shard']) for r in m['rows']}
 fold_keys=set(e.FOLD)
 log('fold_identity_diagnostic',{'fold_key_count':len(fold_keys),'manifest_count':len(manifest_keys),'missing_count':len(manifest_keys-fold_keys),'extra_count':len(fold_keys-manifest_keys),'fold_namespaces':dict(collections.Counter(str(k[0]) for k in fold_keys)),'manifest_namespaces':dict(collections.Counter(k[0] for k in manifest_keys))})
 assert fold_keys==manifest_keys and len(e.FOLD)==6990
 rows=json.loads(pathlib.Path('corpus-output/summary.json').read_text())['rows']
 assert [r['shard'] for r in rows]==ids
 for r in rows:
  x=expected[r['shard']]
  assert (r['seed'],r['logHash'],r['files']['paipu.json'],r['files']['wallOrder.json'])==(x['seed'],x['logHash'],x['paipuSha256'],x['wallSha256'])
  assert r['fallbacks']==0
 # Snapshot code-only files before feature execution; output only newly generated result arrays and metadata.
 roots=list(dict.fromkeys([P,e.OUT]))
 before={q.resolve() for d in roots if d.exists() for q in d.rglob('*') if q.is_file()}

 root=pathlib.Path('/tmp/mlab_private')
 for q in ['dev_paipu','dev_wall']:(root/q).mkdir(parents=True,exist_ok=True,mode=0o700)
 p=root/'dev_paipu'/f'cloud_extension_{first:04d}_{last:04d}.zip'
 w=root/'dev_wall'/p.name
 frames=[];states=[];counts=collections.Counter();groups=set()
 with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z,zipfile.ZipFile(w,'w',compression=zipfile.ZIP_DEFLATED) as zw:
  for i in ids:
   assert ('ext',i) in e.FOLD
   base=pathlib.Path('/tmp/corpus-stage')/str(i)
   raw=(base/'paipu.json').read_bytes()
   z.writestr(f'ext/{i}/paipu.json',raw)
   zw.writestr(f'ext/{i}/wallOrder.json',(base/'wallOrder.json').read_bytes())
   a,b,c=e.replay(orjson.loads(raw),i+10000,e.FOLD['ext',i]);g=set(map(int,a[:,e.COLS.index('group')]));assert g=={i+10000} and not g.intersection(groups);groups.update(g);frames.append(a);states.append(b);counts.update(c)
 a=np.concatenate(frames);st=np.concatenate(states);dst=e.OUT/(p.stem+'.npz')
 np.savez_compressed(dst,rows=a,states=st);dst.with_suffix('.json').write_text(json.dumps({'matches':n,'rows':len(a)}))
 log('base',{'matches':n,'rows':len(a),'counts':dict(counts)})
 log('timeline',timeline(p));log('selected_secondary',secondary(dst));log('structural',structure(dst,False));log('all_secondary',secondary_all(dst))
 log('public',public(dst));log('common',common(dst));log('roles',roles(dst));log('targets',targets(p))
 # Isolate public reach masks from teacher labels, retaining original v6 identity assertions.
 F={k:i for i,k in enumerate(e.COLS)}
 with np.load(P/'target_exact'/(p.stem+'.npz')) as f:y=f['values'][:,:53]
 assert np.array_equal(y[:,:4],a[:,[F[k] for k in ['group','hand_index','event_index','seat']]])
 r=y[:,16:53].astype(np.uint8);assert (r&~st[:,71:108]==0).all();rr=np.arange(len(r));assert ((r[rr,st[:,157]]&np.where(st[:,158],2,1)>0)|(st[:,159]==0)).all()
 o=P/'reach_v4';o.mkdir(mode=0o700,exist_ok=True);np.savez_compressed(o/(p.stem+'.npz'),ids=y[:,:4],reach=r);(o/(p.stem+'.json')).write_text(json.dumps({'matches':n,'rows':len(a),'reach_concrete':int(((r&1)+(r>>1)).sum()),'mismatch':0}))
 del y,r
 log('selected_next',next_selected(p));log('selected_score',selected_score(p));log('observed',observed(p));log('all_score',score_all(p))
 result=audit(dst);assert result['matches']==n and result['decisions']==len(a) and result['columns']==637 and result['mismatch']==0 and result['ordinary']==counts['concrete_ordinary_options']
 log('CLOUD_FULL_FEATURE_BATCH_PASS',result)
 out=pathlib.Path('cloud-feature-output');out.mkdir(mode=0o700)
 files={}
 for k,d in enumerate(roots):
  for q in sorted(d.rglob('*')):
   if q.is_file() and q.resolve() not in before and q.suffix in ('.npz','.npy','.json'):
    files.setdefault(q.resolve(),f'results/{k}/{q.relative_to(d)}')
 assert len(files)>=10 and any(q.suffix=='.npz' for q in files)
 index=[{'path':v,'bytes':q.stat().st_size,'sha256':hashlib.sha256(q.read_bytes()).hexdigest()} for q,v in files.items()]
 manifest={'schema':'cloud-extension-feature-batch-v1','namespace':'extension','first':first,'last':last,'shards':ids,'identityManifestSha256':hashlib.sha256(ident).hexdigest(),'featureSource':'65d69389f045929d989e3c8a523c351e04f1b2fc','audit':result,'files':index}
 archive=pathlib.Path('/tmp/cloud-feature-results.zip')
 with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_STORED) as z:
  z.writestr('manifest.json',json.dumps(manifest,sort_keys=True,default=int))
  for q,v in files.items():z.write(q,v)
 with zipfile.ZipFile(archive) as z:assert z.testzip() is None
 cert=pathlib.Path('handoff/learning-corpus/corpus-recipient.pem')
 assert hashlib.sha256(cert.read_bytes()).hexdigest()=='1debc2c919b3279acb0281e625b4fdb355454e713e45ca2357b9492a213cfd7a'
 dest=out/'features.zip.cms'
 subprocess.run(['openssl','cms','-encrypt','-binary','-aes-256-gcm','-in',str(archive),'-out',str(dest),'-outform','DER',str(cert)],check=True)
 subprocess.run(['openssl','cms','-cmsout','-inform','DER','-in',str(dest),'-noout'],check=True)
 h=hashlib.sha256(dest.read_bytes()).hexdigest()
 receipt={'namespace':'extension','first':first,'last':last,'matches':n,'shards':ids,'decisions':int(result['decisions']),'ordinary':int(result['ordinary']),'reach':int(result['reach']),'mismatch':0,'columns':637,'files':len(files),'cmsSha256':h,'bytes':dest.stat().st_size,'identityManifestSha256':hashlib.sha256(ident).hexdigest(),'featureSource':'65d69389f045929d989e3c8a523c351e04f1b2fc'}
 (out/'receipt.json').write_text(json.dumps(receipt,sort_keys=True))
 log('CLOUD_ENCRYPTED_FEATURE_BATCH_PASS',receipt)
if __name__=='__main__':main()
