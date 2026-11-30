# Preserve original replay implementation, change only selection to an exact development whitelist.
import os,json,hashlib,pathlib,runpy,sys
ids=json.loads(os.environ['SHARDS_JSON'])
assert ids==sorted(set(ids)) and 1<=len(ids)<=32 and all(type(i) is int and 11<=i<=9030 for i in ids)
raw=pathlib.Path('/tmp/cloud-identities/development-identities.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='bbf7e5dfef463ff1111efa44ed87fed2746fd1c00f41bd38e5ef3c2400b3527d'
m=json.loads(raw);assert len(m['rows'])==6990
expected={r['shard']:r for r in m['rows'] if r['namespace']=='extension'}
assert len(expected)==6020 and set(ids)<=set(expected)
p=pathlib.Path('handoff/learning-corpus/collect-1000.py')
s=p.read_text()
def patch(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
patch("first,last=map(int,sys.argv[1:3]); assert 1<=first<=last<=plan['count'] and last-first<plan['batchSize']", "ids=json.loads(os.environ['SHARDS_JSON']); first,last=ids[0],ids[-1]; assert 11<=first<=last<=plan['count'] and 1<=len(ids)<=32; assert all(entries[i-1]['seed']==expected_seeds[i] for i in ids)")
patch("for i in range(first,last+1):","for i in ids:")
patch("planned=last-first+1","planned=len(ids)")
patch("len(summaries)!=last-first+1","len(summaries)!=len(ids)")
# Retain all other source and actual output checks; exact original seed/log/paipu/wall hash checked by feature wrapper.
sys.argv=[str(p)]
exec(compile(s,str(p),'exec'),{'__name__':'__main__','__file__':str(p.resolve()),'expected_seeds':{i:expected[i]['seed'] for i in ids}})
