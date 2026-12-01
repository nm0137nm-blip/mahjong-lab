import io,json,zipfile,unittest
from private_feature_intake import unpack_plain,sha,IDENTITY,SOURCE,members
def fixture(bad=None):
 r={'namespace':'initial','first':1,'last':1,'matches':1,'decisions':2,'ordinary':4,'reach':1,'columns':637,'mismatch':0,'files':1}
 data=b'synthetic data only'
 path='results/0/synthetic.json'
 m={'schema':'cloud-initial-feature-batch-v1','namespace':'initial','first':1,'last':1,'shards':[1],'identityManifestSha256':IDENTITY,'featureSource':SOURCE,'audit':{k:r[k] for k in ('matches','decisions','ordinary','reach','columns','mismatch')},'files':[{'path':path,'bytes':len(data),'sha256':sha(data)}]}
 if bad=='holdout':m['shards']=[2];m['first']=m['last']=r['first']=r['last']=2
 if bad=='column':m['audit']['columns']=636
 if bad=='hash':m['files'][0]['sha256']='0'*64
 if bad=='source':m['featureSource']='0'*40
 if bad=='path':path='../escape.json';m['files'][0]['path']=path
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  z.writestr('manifest.json',json.dumps(m));z.writestr(path,data)
  if bad=='extra':z.writestr('extra.json','{}')
 return b.getvalue(),r
class Test(unittest.TestCase):
 def test_valid(self):
  b,r=fixture();self.assertEqual(unpack_plain(b,r,{('initial',1)},None),{('initial',1)})
 def test_rejections(self):
  for bad in ('holdout','column','hash','source','path','extra'):
   with self.subTest(bad=bad),self.assertRaises(ValueError):
    b,r=fixture(bad);unpack_plain(b,r,{('initial',1)},None)
if __name__=='__main__':unittest.main()
