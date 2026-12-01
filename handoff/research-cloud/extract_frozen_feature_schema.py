"""Static source-only schema extraction; pinned code bundle, no corpus or feature module import."""
import ast, hashlib, json, pathlib, re, types, zipfile
BUNDLE='fbe260eec2ddd3e730eb64ef13d1394b10bd1fc39779506d220d681156bd3bd1'
class ModuleView:
 def __init__(self,resolver,module):self.resolver=resolver;self.module=module
 def __getattr__(self,key):
  if key.startswith('_'):raise AttributeError(key)
  return self.resolver.get(self.module,key)
class Resolver:
 def __init__(self,path):
  with zipfile.ZipFile(path) as z:
   self.trees={pathlib.PurePosixPath(n).stem:ast.parse(z.read(n).decode(),filename=n) for n in z.namelist() if n.endswith('.py')}
  self.cache={};self.active=set()
 def get(self,module,key):
  ident=(module,key)
  if ident in self.cache:return self.cache[ident]
  if ident in self.active:raise ValueError(f'cyclic schema definition {ident}')
  self.active.add(ident)
  try:
   tree=self.trees[module]
   assignments=[];aliases={}
   for node in tree.body:
    if isinstance(node,(ast.Assign,ast.AnnAssign)):
     targets=node.targets if isinstance(node,ast.Assign) else [node.target]
     if any(isinstance(t,ast.Name) and t.id==key for t in targets):assignments.append(node.value)
    elif isinstance(node,ast.Import):
     for a in node.names:aliases[a.asname or a.name]=(a.name,None)
    elif isinstance(node,ast.ImportFrom):
     for a in node.names:aliases[a.asname or a.name]=(node.module,a.name)
   if not assignments:
    mod,attr=aliases[key]
    value=ModuleView(self,mod) if attr is None else self.get(mod,attr)
   else:
    if len(assignments)!=1:raise ValueError(f'ambiguous static schema {ident}')
    expr=assignments[0]
    # Only literal/sequence/comprehension/format operations on pinned source assignments.
    safe=(ast.Expression,ast.Constant,ast.List,ast.Tuple,ast.Set,ast.Dict,ast.Name,ast.Load,ast.Store,ast.BinOp,ast.Add,ast.Mult,ast.Sub,ast.UnaryOp,ast.USub,ast.ListComp,ast.SetComp,ast.DictComp,ast.GeneratorExp,ast.comprehension,ast.JoinedStr,ast.FormattedValue,ast.Attribute,ast.Call,ast.Subscript,ast.Slice,ast.Compare,ast.Eq,ast.NotEq,ast.In,ast.NotIn,ast.IfExp,ast.BoolOp,ast.And,ast.Or,ast.UnaryOp,ast.Not,ast.Starred,ast.keyword)
    for n in ast.walk(expr):
     if not isinstance(n,safe):raise ValueError(f'unsupported schema expression {ident}: {type(n).__name__}')
     if isinstance(n,ast.Attribute) and n.attr.startswith('_'):raise ValueError('private attribute')
     if isinstance(n,ast.Call):
      plain=isinstance(n.func,ast.Name) and n.func.id in ('range','len','list','tuple','set','dict','str','int','sorted','enumerate','zip','sum','any','all')
      string_method=isinstance(n.func,ast.Attribute) and n.func.attr in ('startswith','endswith','replace','split','join','format')
      if not (plain or string_method):raise ValueError(f'unsupported call {ident}: {ast.unparse(n)}')
    env={'__builtins__':{},'range':range,'len':len,'list':list,'tuple':tuple,'set':set,'dict':dict,'str':str,'int':int,'sorted':sorted,'enumerate':enumerate,'zip':zip,'sum':sum,'any':any,'all':all}
    obj=compile(ast.Expression(expr),'<schema>','eval')
    for _ in range(100):
     try:value=eval(obj,env);break
     except NameError as e:
      name=e.name
      if not name or name in env:raise
      env[name]=self.get(module,name)
    else:raise ValueError('schema resolution limit')
   self.cache[ident]=value
   return value
  finally:self.active.remove(ident)
def main():
 p=pathlib.Path('/tmp/code.zip')
 if hashlib.sha256(p.read_bytes()).hexdigest()!=BUNDLE:raise ValueError('bundle digest')
 r=Resolver(p)
 x=r.get('join_candidate_v5','COLS');y=r.get('observed_outcome','COLS');base=r.get('extract_candidates','COLS')
 assert len(x)==len(set(x))==637 and len(y)==len(set(y))==52
 assert not set(x)&set(y)
 assert not set(x)&{'group','fold','seat','hand_index','event_index','seed','y','net','immediate','final_rank'}
 assert base[-9:]==['group','fold','seat','y','net','immediate','final_rank','hand_index','event_index']
 d={'featureSource':'65d69389f045929d989e3c8a523c351e04f1b2fc','bundleSha256':BUNDLE,'X':x,'Y_observed':y,'base_columns':base,'id_order':['group','fold','seat','hand_index','event_index'],'na':-99,'scope':'static source registry; no data semantic or leak certification'}
 blob=json.dumps(d,sort_keys=True,separators=(',',':')).encode()
 pathlib.Path('/tmp/feature-source-schema.json').write_bytes(blob)
 print('SOURCE_SCHEMA_PASS '+json.dumps({'x':len(x),'y':len(y),'sha256':hashlib.sha256(blob).hexdigest()}))
 print('SOURCE_SCHEMA_JSON '+blob.decode())
if __name__=='__main__':main()
