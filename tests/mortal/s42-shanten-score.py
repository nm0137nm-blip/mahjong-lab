"""Trace pinned native shanten lookups and scoring arithmetic on the two
original SP recurrence fixtures. Log actual calls and verify independently.
No learned approximation and no change to numeric calculations.
"""
import gzip,hashlib,importlib.util,json,os,subprocess,sys
from pathlib import Path
import numpy as np
ROOT=Path(os.environ.get('MORTAL_SOURCE','/tmp/Mortal'))
def loadmod(name):
    p=Path(__file__).with_name(name+'.py')
    spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
dp=loadmod('s42-sp-recursion')
def checked(rel,sha):
    p=ROOT/rel
    assert subprocess.check_output(['git','hash-object',str(p)],text=True).strip()==sha
    return p,p.read_text()
def patch():
    p,s=checked('libriichi/src/algo/shanten.rs','4d6a75062178d99340fd4566a7f37b74580abcfa')
    for name in ('normal','all'):
        needle=f'pub fn calc_{name}(tiles: &[u8; 34], len_div3: u8) -> i8 {{'
        assert s.count(needle)==1
        wrapper=needle+f'''
    let value = s42_original_{name}(tiles, len_div3);
    eprintln!("S42_SHANTEN {{}}", serde_json::json!({{"kind":"{name}","hand":tiles.to_vec(),"len_div3":len_div3,"value":value}}));
    value
}}
fn s42_original_{name}(tiles: &[u8; 34], len_div3: u8) -> i8 {{
'''
        s=s.replace(needle,wrapper)
    p.write_text(s)
    p,s=checked('libriichi/src/algo/agari.rs','555536b1c9734d52f58a3543afc5cf938a832d69')
    needle='pub fn agari(&self, additional_hans: u8, doras: u8) -> Option<Agari> {'
    s=dp.replace_once(s,needle,needle+'''
        let result = self.s42_original_agari(additional_hans, doras);
        let value = match result {
            Some(Agari::Normal {fu,han}) => serde_json::json!({"fu":fu,"han":han}),
            Some(Agari::Yakuman(n)) => serde_json::json!({"yakuman":n}),
            None => serde_json::Value::Null
        };
        eprintln!("S42_AGARI {}",serde_json::json!({"hand":self.tehai.to_vec(),
            "tile":self.winning_tile,"menzen":self.is_menzen,"bakaze":self.bakaze,"jikaze":self.jikaze,
            "ron":self.is_ron,"additional":additional_hans,"doras":doras,"result":value}));
        result
    }
    fn s42_original_agari(&self, additional_hans: u8, doras: u8) -> Option<Agari> {
''')
    needle='fn search_yakus<const RETURN_IF_ANY: bool>(&self) -> Option<Agari> {'
    s=dp.replace_once(s,needle,needle+'''
        eprintln!("S42_YAKU_BEGIN {}", serde_json::json!({"hand":self.sup.tehai.to_vec(),"tile":self.sup.winning_tile,
            "pair":self.pair_tile,"kotsu":self.menzen_kotsu.to_vec(),"shuntsu":self.menzen_shuntsu.to_vec(),
            "chis":self.sup.chis,"pons":self.sup.pons,"minkans":self.sup.minkans,"ankans":self.sup.ankans,
            "bakaze":self.sup.bakaze,"jikaze":self.sup.jikaze,"menzen":self.sup.is_menzen,
            "ron":self.sup.is_ron,"early":RETURN_IF_ANY,"chitoi":self.div.has_chitoi}));
        let result = self.s42_original_yakus::<RETURN_IF_ANY>();
        let value = match result {
            Some(Agari::Normal {fu,han}) => serde_json::json!({"fu":fu,"han":han}),
            Some(Agari::Yakuman(n)) => serde_json::json!({"yakuman":n}),
            None => serde_json::Value::Null
        };
        eprintln!("S42_YAKU_END {}",value);
        result
    }
    fn s42_original_yakus<const RETURN_IF_ANY: bool>(&self) -> Option<Agari> {
''')
    s=dp.replace_once(s,'                $($block)*;\n                if RETURN_IF_ANY {','''                let before_han = han;
                let before_yakuman = yakuman;
                $($block)*;
                eprintln!("S42_YAKU_RULE {}", serde_json::json!({"source_line":line!(),"han":han-before_han,"yakuman":yakuman-before_yakuman}));
                if RETURN_IF_ANY {''')
    needle='fn calc_fu(&self, has_pinfu: bool) -> u8 {'
    s=dp.replace_once(s,needle,needle+'''
        let value = self.s42_original_fu(has_pinfu);
        eprintln!("S42_FU {}",serde_json::json!({"hand":self.sup.tehai.to_vec(),"tile":self.sup.winning_tile,
            "pair":self.pair_tile,"kotsu":self.menzen_kotsu.to_vec(),"shuntsu":self.menzen_shuntsu.to_vec(),
            "pons":self.sup.pons,"minkans":self.sup.minkans,"ankans":self.sup.ankans,"bakaze":self.sup.bakaze,
            "jikaze":self.sup.jikaze,"menzen":self.sup.is_menzen,"ron":self.sup.is_ron,"chitoi":self.div.has_chitoi,
            "pinfu":has_pinfu,"minkou":self.winning_tile_makes_minkou,"fu":value}));
        value
    }
    fn s42_original_fu(&self, has_pinfu: bool) -> u8 {
''')
    p.write_text(s)
    p,s=checked('libriichi/src/algo/point.rs','08754a4516d5164be0f37ff0b854bf31fde21e06')
    s=dp.replace_once(s,'pub fn calc(is_oya: bool, fu: u8, han: u8) -> Self {','''pub fn calc(is_oya: bool, fu: u8, han: u8) -> Self {
        let result=Self::s42_original_calc(is_oya,fu,han);
        eprintln!("S42_POINT {}",serde_json::json!({"oya":is_oya,"fu":fu,"han":han,"ron":result.ron,"ko":result.tsumo_ko,"oya_payment":result.tsumo_oya}));
        result
    }
    fn s42_original_calc(is_oya: bool, fu: u8, han: u8) -> Self {''')
    p.write_text(s)
def read_table(name,size):
    p=ROOT/'libriichi/src/algo/data'/name
    raw=np.frombuffer(gzip.decompress(p.read_bytes()),dtype=np.uint8)
    assert len(raw)==size*5
    table=np.empty(raw.size*2,np.uint8);table[::2]=raw&15;table[1::2]=raw>>4
    return table.reshape(-1,10),hashlib.sha256(p.read_bytes()).hexdigest()
def normal(tiles,m,suit,honor):
    def lookup(t,tab):
        idx=0
        for c in t:idx=idx*5+c
        return tab[idx].astype(int).tolist() if idx<len(tab) else [0]*10
    lhs=lookup(tiles[:9],suit);steps=[lhs.copy()]
    for t in [tiles[9:18],tiles[18:27]]:
        rhs=lookup(t,suit)
        for j in range(5+m,4,-1):
            lhs[j]=min([lhs[j]+rhs[0],lhs[0]+rhs[j]]+[v for k in range(5,j) for v in (lhs[k]+rhs[j-k],lhs[j-k]+rhs[k])])
        for j in range(m,-1,-1):lhs[j]=min([lhs[j]+rhs[0]]+[lhs[k]+rhs[j-k] for k in range(j)])
        steps.append(lhs.copy())
    rhs=lookup(tiles[27:],honor);j=m+5
    lhs[j]=min([lhs[j]+rhs[0],lhs[0]+rhs[j]]+[v for k in range(5,j) for v in (lhs[k]+rhs[j-k],lhs[j-k]+rhs[k])])
    steps.append(lhs.copy());return lhs[j]-1,steps
def check_fu(r):
    if r['chitoi']:return 25
    def terminal(t):return t>=27 or t%9 in (0,8)
    v=20
    for t in r['kotsu']:
        v+=(2 if r['minkou'] and t==r['tile'] else 4)*(2 if terminal(t) else 1)
    for k,m in [('pons',2),('ankans',16),('minkans',8)]:
        v+=sum(m*(2 if terminal(t) else 1) for t in r[k])
    t=r['pair'];v+=2 if t>=31 else 2*int(t==r['bakaze'])+2*int(t==r['jikaze'])
    if v==20:
        return 30 if not r['menzen'] else (30 if r['ron'] else 20) if r['pinfu'] else (40 if r['ron'] else 30)
    v+=2 if not r['ron'] else 10 if r['menzen'] else 0
    if not r['minkou'] and (t==r['tile'] or any(s+1==r['tile'] or s%9==0 and s+2==r['tile'] or s%9==6 and s==r['tile'] for s in r['shuntsu'])):v+=2
    return (v+9)//10*10
def point(fu,han,oya):
    base=8000 if han>=13 else 6000 if han>=11 else 4000 if han>=8 else 3000 if han>=6 else 2000 if han>=5 else min(2000,fu*2**(han+2))
    rnd=lambda v:(v+99)//100*100
    return {'ron':rnd(base*(6 if oya else 4)),'ko':rnd(base*(2 if oya else 1)),'oya_payment':0 if oya else rnd(base*2)}
def verify(path):
    p=subprocess.run([sys.executable,str(Path(__file__).with_name('s42-sp-recursion.py')),'replay',path],capture_output=True,text=True)
    if p.returncode:raise RuntimeError(p.stderr[-3000:])
    suit,sh=read_table('shanten_suhai.bin.gz',1940777);honor,hh=read_table('shanten_jihai.bin.gz',78032)
    rows={};shantens={};calls=0;agaris=[];yakus=[];fu_rows=[];points=[];scores=[];case=None;pending=None
    for line in p.stderr.splitlines():
        if line.startswith('S42_DP_CASE '):case=line[12:]
        elif line.startswith('S42_SP_INPUT '):rows[case]=json.loads(line[13:])
        elif line.startswith('S42_SHANTEN '):
            r=json.loads(line[12:]);k=(r['kind'],tuple(r['hand']),r['len_div3']);calls+=1
            if k in shantens:assert shantens[k]['value']==r['value'];continue
            tiles=r['hand'];m=r['len_div3'];v,steps=normal(tiles,m,suit,honor)
            pairs=sum(t>=2 for t in tiles);kinds=sum(t>0 for t in tiles)
            chi=6-pairs+max(0,7-kinds);yao=[tiles[i] for i in (0,8,9,17,18,26,27,28,29,30,31,32,33)]
            kok=13-sum(t>0 for t in yao)-int(any(t>=2 for t in yao))
            expected=v if r['kind']=='normal' or v<=0 or m<4 else min(v,chi,kok)
            assert expected==r['value'],(r,expected)
            r.update(normal=v,chitoi=chi,kokushi=kok,table_steps=steps);shantens[k]=r
        elif line.startswith('S42_YAKU_BEGIN '):
            assert pending is None;pending=json.loads(line[15:]);pending['rules']=[]
        elif line.startswith('S42_YAKU_RULE '):
            assert pending is not None;pending['rules'].append(json.loads(line[14:]))
        elif line.startswith('S42_YAKU_END '):
            assert pending is not None;v=json.loads(line[13:]);han=sum(x['han'] for x in pending['rules']);yak=sum(x['yakuman'] for x in pending['rules'])
            assert (v is None and han==yak==0) or (v is not None and (v.get('yakuman')==yak if yak else v.get('han')==han))
            pending['result']=v;yakus.append(pending);pending=None
        elif line.startswith('S42_AGARI '):agaris.append(json.loads(line[11:]))
        elif line.startswith('S42_FU '):
            r=json.loads(line[7:]);assert check_fu(r)==r['fu'];fu_rows.append(r)
        elif line.startswith('S42_POINT '):
            r=json.loads(line[10:]);assert all(r[k]==v for k,v in point(r['fu'],r['han'],r['oya']).items());points.append(r)
        elif line.startswith('S42_SCORE '):
            r=json.loads(line[10:]);r['case']=case;scores.append(r)
    assert pending is None and calls and yakus and fu_rows and points and scores
    # Terminal expected scores: actual hand, red tiles, unknown indicator counts,
    # actual riichi configuration and ordinary rounded point table.
    def deaka(t):return [4,13,22][t-34] if 34<=t<=36 else t
    def prev(t):return t//9*9+(t%9+8)%9 if t<27 else 27+(t-27+3)%4 if t<31 else 31+(t-31+2)%3
    def nxt(t):return t//9*9+(t%9+1)%9 if t<27 else 27+(t-27+1)%4 if t<31 else 31+(t-31+1)%3
    maxscore=0.
    for r in scores:
        cfg=rows[r['case']]['config'];st=r['state'];hand=st['hand'];wall=st['wall']
        ag=[a for a in agaris if a['hand']==hand and a['tile']==deaka(r['win_tile']) and a['bakaze']==cfg['bakaze'] and a['jikaze']==cfg['jikaze'] and a['doras']==r['num_doras'] and a['additional']==r['additional_yakus'] and a['result']=={'fu':r['fu'],'han':r['han']}]
        assert ag,'agari boundary link'
        assert sum(hand[nxt(deaka(d))] for d in cfg['dora_indicators'])+sum(st['red'])+cfg['num_doras_in_fuuro']==r['num_doras']
        assert len(cfg['dora_indicators'])==1 and cfg['prefer_riichi'] and cfg['is_menzen']
        counts=[0]*5
        for i,n in enumerate(hand):
            if n:counts[n]+=wall[prev(i)]
        total=sum(wall);counts[0]=total-sum(counts)
        F=np.float32;expected=[]
        for bonus in range(4):
            v=F(0)
            for j,n in enumerate(counts):
                if not n:continue
                pay=point(r['fu'],r['han']+bonus+j,r['is_oya'])
                totalpay=3*pay['ko'] if r['is_oya'] else 2*pay['ko']+pay['oya_payment']
                v=F(v+F(F(totalpay)*F(F(n)/F(total))))
            expected.append(float(v))
        maxscore=max(maxscore,max(abs(a-b) for a,b in zip(expected,r['scores'])))
        assert np.allclose(expected,r['scores'],rtol=2e-6,atol=2e-5)
        r['ura_indicator_counts']=counts;r['reconstructed_scores']=expected
    report={'scope':'Original 0/1-shanten fictional cases. Exact shanten table lookup and min arithmetic; actual fired yaku rule increments, independent fu and point arithmetic, single-indicator ura expectation and link to original agari boundary. Yaku predicate logic and original table generation are not independently reconstructed; tables are pinned static constants. Limited fixture scope.','shanten_calls':calls,'unique_shanten':len(shantens),'table_sha256':{'suit':sh,'honor':hh},'yaku_divisions':len(yakus),'yaku_rules':sum(len(r['rules']) for r in yakus),'fu_calls':len(fu_rows),'point_calls':len(points),'terminal_scores':len(scores),'max_score_error':maxscore,'shantens':list(shantens.values()),'agari':agaris,'yakus':yakus,'fu':fu_rows,'points':points,'scores':scores}
    Path('s42-shanten-score-report.json').write_text(json.dumps(report,allow_nan=False))
    Path('s42-agari-instrumented-source.rs').write_text((ROOT/'libriichi/src/algo/agari.rs').read_text())
    print('S42_SHANTEN_SCORE_COMPLETE '+json.dumps({k:v for k,v in report.items() if k not in ('scope','shantens','agari','yakus','fu','points','scores')}),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='patch':patch()
    else:verify(sys.argv[2])
