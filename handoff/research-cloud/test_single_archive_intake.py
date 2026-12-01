import json,pathlib,tempfile,unittest,zipfile,os
from single_archive_intake import verify_original,receipt_keys,finalize,IDENTITY,SOURCE,sha
def sample(root):
 p=root/'one.zip';cms=b'synthetic ciphertext only'
 r={'namespace':'initial','first':1,'last':1,'matches':1,'decisions':2,'ordinary':4,'reach':1,'columns':637,'mismatch':0,'files':1,'bytes':len(cms),'cmsSha256':sha(cms),'identityManifestSha256':IDENTITY,'featureSource':SOURCE}
 with zipfile.ZipFile(p,'w') as z:z.writestr('receipt.json',json.dumps(r));z.writestr('features.zip.cms',cms)
 b=p.read_bytes()
 a={'artifactId':1,'name':'cloud-feature-initial-1-1','archiveBytes':len(b),'archiveSha256':sha(b),'cmsBytes':len(cms),'cmsSha256':sha(cms),'matches':1}
 return p,a,r,cms
class Test(unittest.TestCase):
 def test_original(self):
  with tempfile.TemporaryDirectory() as td:
   p,a,r,cms=sample(pathlib.Path(td));self.assertEqual(verify_original(p,a,{('initial',1)}),(r,{('initial',1)},cms))
 def test_digest_and_holdout(self):
  with tempfile.TemporaryDirectory() as td:
   p,a,r,cms=sample(pathlib.Path(td))
   for change in ({'archiveSha256':'0'*64},{'archiveBytes':1},{'cmsSha256':'0'*64},{'matches':2},{'name':'cloud-feature-initial-2-2'}):
    with self.subTest(change=change),self.assertRaises(ValueError):verify_original(p,a|change,{('initial',1)})
   with self.assertRaises(ValueError):verify_original(p,a,{('initial',2)})
 def test_bad_receipt(self):
  with tempfile.TemporaryDirectory() as td:
   p,a,r,cms=sample(pathlib.Path(td))
   for change in ({'columns':636},{'mismatch':1},{'featureSource':'0'*40},{'reach':-1},{'last':2}):
    with self.subTest(change=change),self.assertRaises(ValueError):receipt_keys(r|change,a,{('initial',1)})
 def test_incomplete(self):
  with tempfile.TemporaryDirectory() as td:
   with self.assertRaises(ValueError):finalize(pathlib.Path(td),{('initial',1)},{1:{}})
if __name__=='__main__':unittest.main()
