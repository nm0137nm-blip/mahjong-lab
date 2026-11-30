import json, pathlib, zipfile, hashlib, collections, sys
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
 root=pathlib.Path('/tmp/mlab_private')
 for q in ['dev_paipu','dev_wall']:(root/q).mkdir(parents=True,exist_ok=True,mode=0o700)
 p=root/'dev_paipu'/'pilot_initial_1_2.zip'
 w=root/'dev_wall'/p.name
 frames=[];states=[];counts=collections.Counter()
 with zipfile.ZipFile(p,'w',compression=zipfile.ZIP_DEFLATED) as z,zipfile.ZipFile(w,'w',compression=zipfile.ZIP_DEFLATED) as zw:
  for i in [1,2]:
   assert ('initial',i) in e.FOLD
   base=pathlib.Path('/tmp/corpus-stage')/str(i)
   raw=(base/'paipu.json').read_bytes()
   z.writestr(f'initial/{i}/paipu.json',raw)
   zw.writestr(f'initial/{i}/wallOrder.json',(base/'wallOrder.json').read_bytes())
   a,b,c=e.replay(orjson.loads(raw),i,e.FOLD['initial',i]);frames.append(a);states.append(b);counts.update(c)
 a=np.concatenate(frames);st=np.concatenate(states);dst=e.OUT/(p.stem+'.npz')
 np.savez_compressed(dst,rows=a,states=st);dst.with_suffix('.json').write_text(json.dumps({'matches':2,'rows':len(a)}))
 log('base',{'matches':2,'rows':len(a),'counts':dict(counts)})
 log('timeline',timeline(p));log('selected_secondary',secondary(dst));log('structural',structure(dst,False));log('all_secondary',secondary_all(dst))
 log('public',public(dst));log('common',common(dst));log('roles',roles(dst));log('targets',targets(p))
 # Isolate public reach masks from teacher labels, retaining original v6 identity assertions.
 F={k:i for i,k in enumerate(e.COLS)}
 with np.load(P/'target_exact'/(p.stem+'.npz')) as f:y=f['values'][:,:53]
 assert np.array_equal(y[:,:4],a[:,[F[k] for k in ['group','hand_index','event_index','seat']]])
 r=y[:,16:53].astype(np.uint8);assert (r&~st[:,71:108]==0).all();rr=np.arange(len(r));assert ((r[rr,st[:,157]]&np.where(st[:,158],2,1)>0)|(st[:,159]==0)).all()
 o=P/'reach_v4';o.mkdir(mode=0o700,exist_ok=True);np.savez_compressed(o/(p.stem+'.npz'),ids=y[:,:4],reach=r);(o/(p.stem+'.json')).write_text(json.dumps({'matches':2,'rows':len(a),'reach_concrete':int(((r&1)+(r>>1)).sum()),'mismatch':0}))
 del y,r
 log('selected_next',next_selected(p));log('selected_score',selected_score(p));log('observed',observed(p));log('all_score',score_all(p))
 result=audit(dst);assert result['matches']==2 and result['decisions']==len(a) and result['columns']==637 and result['mismatch']==0 and result['ordinary']==counts['concrete_ordinary_options']
 log('CLOUD_FULL_FEATURE_PILOT_PASS',result)
if __name__=='__main__':main()
