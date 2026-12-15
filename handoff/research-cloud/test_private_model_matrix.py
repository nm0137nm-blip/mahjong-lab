import pathlib,tempfile,unittest
import numpy as np
from private_model_matrix import Matrix
class MatrixTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def data(self,g,f):
  ids=np.array([[g,f,0,1,2],[g,f,1,1,3]],dtype=np.int64)
  x=np.arange(2*637,dtype=np.float32).reshape(2,637);x[0,0]=-99
  y=np.zeros((2,52),dtype=np.int32);y[1,0]=-8000
  t=np.array([1,2],dtype=np.int16)
  return ids,x,y,t
 def test_stream_exact(self):
  m=Matrix(self.root/'matrix',4,637,52);a=self.data(1,0);b=self.data(10001,4)
  m.append(*a,{1:0});m.append(*b,{10001:4})
  self.assertEqual(m.finish({1:0,10001:4}),{'rows':4,'matches':2,'fold_matches':{'0':1,'4':1}})
  for n,i in [('ids',0),('X',1),('Y',2),('turn',3)]:
   np.testing.assert_array_equal(np.load(m.root/(n+'.npy'),mmap_mode='r',allow_pickle=False),np.concatenate([a[i],b[i]]))
 def test_duplicate_group_rejected(self):
  m=Matrix(self.root/'matrix',4,637,52);a=self.data(1,0);m.append(*a,{1:0})
  with self.assertRaisesRegex(ValueError,'group coverage'):m.append(*a,{1:0})
 def test_wrong_fold_rejected(self):
  m=Matrix(self.root/'matrix',2,637,52)
  with self.assertRaisesRegex(ValueError,'fold identity'):m.append(*self.data(1,0),{1:1})
 def test_duplicate_event_rejected(self):
  m=Matrix(self.root/'matrix',2,637,52);ids,x,y,t=self.data(1,0);ids[1]=ids[0]
  with self.assertRaisesRegex(ValueError,'duplicate decision'):m.append(ids,x,y,t,{1:0})
 def test_incomplete_rejected(self):
  m=Matrix(self.root/'matrix',4,637,52);m.append(*self.data(1,0),{1:0})
  with self.assertRaisesRegex(ValueError,'matrix incomplete'):m.finish({1:0})
 def test_nonfinite_rejected(self):
  m=Matrix(self.root/'matrix',2,637,52);ids,x,y,t=self.data(1,0);x[0,0]=np.nan
  with self.assertRaisesRegex(ValueError,'nonfinite'):m.append(ids,x,y,t,{1:0})
if __name__=='__main__':unittest.main()
