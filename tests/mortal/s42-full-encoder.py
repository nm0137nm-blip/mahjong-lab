"""Complete v4 encoder reconstruction from actual captured state and SP outputs.
Independent Python encoding of every channel and legal mask, plus raw event
field checks on the bounded initial-turn fixture set. No fitted parameters.
"""
import importlib.util,json,sys,subprocess
from pathlib import Path
import numpy as np
p=Path(__file__).with_name('s42-source-entry.py')
spec=importlib.util.spec_from_file_location('entry',p);entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
TILES=[f'{n}{s}' for s in 'mps' for n in range(1,10)]+list('ESWNPFC')+['5mr','5pr','5sr','?']
def tid(t):return TILES.index(t) if isinstance(t,str) else int(t)
def deaka(t):
    t=tid(t);return [4,13,22][t-34] if 34<=t<=36 else t
def red(t):return 34<=tid(t)<=36
def nxt(t):
    t=deaka(t);return t//9*9+(t%9+1)%9 if t<27 else 27+(t-27+1)%4 if t<31 else 31+(t-31+1)%3
def priority(t):return ([6,5,4,3,2,3,4,5,6]*3+[7]*7+[1]*3+[0])[t],-t
def patch():
    # Only add read-only logging at the original encoder boundary.
    anchor='"last_cans":state.last_cans,"at_kan_select":self.at_kan_select,'
    extra='"discard_aka":if state.last_cans.can_discard {state.discard_candidates_aka().to_vec()} else {vec![false;37]},"unconditional_tenpai":if state.last_cans.can_discard && state.shanten <= 1 {state.discard_candidates_with_unconditional_tenpai().to_vec()} else {vec![false;34]},"dora_factor":state.dora_factor.to_vec(),'
    assert entry.STATE.count(anchor)==1
    entry.STATE=entry.STATE.replace(anchor,anchor+extra)
    entry.patch()
def encode(s,candidates):
    F=np.float32;o=np.zeros((1012,34),dtype=F);m=np.zeros(46,bool);i=0
    def fill(v):
        nonlocal i
        o[i]=v;i+=1
    def one(t):
        nonlocal i
        o[i,deaka(t)]=1;i+=1
    def skip(n):
        nonlocal i
        i+=n
    def tileset(ts):
        nonlocal i
        count=[0]*34
        for t in ts:
            k=deaka(t);o[i+count[k],k]=1;count[k]+=1
            if red(t):o[i+4+tid(t)-34]=1
        i+=7
    def riveritem(k,own):
        nonlocal i
        if k is not None:
            j=i
            if not own:
                if k['chi_pon'] is not None:
                    a,b=sorted(deaka(t) for t in k['chi_pon']['consumed']);o[j,a]=1;o[j+1,b]=1
                j+=2
            for t in k['kan']:o[j,deaka(t)]=1
            d=k['sutehai'];t=d['tile'];o[j+1,deaka(t)]=1
            o[j+2]=red(t);o[j+3]=d['is_dora']
            if not own:o[j+4]=d['is_tedashi'];o[j+5]=d['is_riichi']
        i+=4 if own else 8
    for n in range(4):fill(np.array(s['tehai'])>n)
    for r in s['akas_in_hand']:fill(r)
    for v in s['scores_relative']:
        fill(F(max(0,min(100000,v)))/F(100000));fill(F(max(0,min(30000,v)))/F(30000))
    for j in range(4):fill(s['rank_zero_based']==j)
    for j in range(4):fill(s['kyoku_zero_based']==j)
    fill(F(min(10,s['honba']))/F(10));fill(F(min(10,s['kyotaku']))/F(10))
    one(s['bakaze']);one(s['jikaze']);fill(F(min(1,s['bakaze']-27)*4+s['kyoku_zero_based'])/F(7))
    tileset(s['dora_indicators']);assert i==35
    maxlen=max(map(len,s['kawa']))
    for seat,kawa in enumerate(s['kawa']):
        own=seat==0;w=4 if own else 8
        for seq,n in [(kawa,6),(kawa[::-1],18)]:
            for k in seq[:n]:riveritem(k,own)
            skip((n-min(n,len(seq)))*w)
        for turn,k in enumerate(kawa):
            if k is None:continue
            d=k['sutehai'];t=deaka(d['tile']);v=F(np.exp(F(-.2)*F(maxlen-1-turn)))
            o[i,t]=v
            if not own:
                if d['is_tedashi']:o[i+1,t]=v
                if d['is_riichi']:o[i+2,t]=v
        skip(1 if own else 3)
    assert i==717
    fill(F(s['tiles_left'])/F(69))
    for n in s['doras_owned']:fill(F(min(n,12))/F(12))
    fill(F(min(23,len(s['dora_indicators'])*4+3-s['doras_seen']))/F(23))
    for a in s['kawa_overview']:tileset(a)
    assert i==751
    for a in s['fuuro']:
        for meld in a:
            counts=[0]*34
            for t in meld:
                k=deaka(t);o[i+counts[k],k]=1;counts[k]+=1
                if red(t):o[i+4]=1
            skip(5)
        skip((4-len(a))*5)
    for a in s['ankan']:
        for t in a:o[i,deaka(t)]=1
        skip(1)
    assert i==835
    fill(np.array(s['tiles_seen'],dtype=F)/F(4))
    for name in ('last_tedashis','riichi_sutehais'):
        for d in s[name][1:]:
            if d is None:skip(3);continue
            one(d['tile']);fill(red(d['tile']));fill(d['is_dora'])
    for name in ('riichi_declared','riichi_accepted'):
        for r in s[name][1:]:fill(r)
    fill(s['waits']);fill(s['furiten'])
    for j in range(7):fill(min(6,s['shanten'])==j)
    fill(s['riichi_accepted'][0]);fill(s['at_kan_select']);assert i==871
    c=s['last_cans'];kan=s['at_kan_select']
    passed=any(c[k] for k in ('can_chi_low','can_chi_mid','can_chi_high','can_pon','can_daiminkan','can_ron_agari'))
    if passed:
        t=s['last_kawa_tile'];one(t);fill(red(t));fill(s['dora_factor'][deaka(t)]>0)
        if not kan:m[45]=1
        elif c['can_daiminkan']:m[deaka(t)]=1
    else:skip(3)
    if c['can_discard']:
        for t,v in enumerate(s['discard_aka']):
            if v:
                o[i,deaka(t)]=1
                if not kan:m[t]=1
        skip(1);fill(s['keep_shanten_discards']);fill(s['next_shanten_discards'])
        fill(s['unconditional_tenpai'] if s['shanten']<=1 else 0);fill(s['riichi_declared'][0])
    else:skip(5)
    for k,a in [('can_riichi',37),('can_chi_low',38),('can_chi_mid',39),('can_chi_high',40),('can_pon',41),('can_daiminkan',42)]:
        fill(c[k])
        if c[k] and not kan:m[a]=1
    for k,field in [('can_ankan','ankan_candidates'),('can_kakan','kakan_candidates')]:
        if c[k]:
            for t in s[field]:
                o[i,t]=1
                if kan:m[t]=1
            if not kan:m[42]=1
        skip(1)
    agari=c['can_ron_agari'] or c['can_tsumo_agari'];fill(agari);fill(c['can_ryukyoku'])
    if not kan:m[43]=agari;m[44]=c['can_ryukyoku']
    assert i==889
    # This bounded set must exercise the successful SP-table branch only.
    assert candidates is not None
    maxev=F(candidates[0]['ev'][0]) if candidates and candidates[0]['ev'] else F(0)
    fill(min(F(100000),maxev)/F(100000));fill(min(F(30000),maxev)/F(30000))
    if c['can_discard']:
        for a in candidates:
            for t,n in a['required']:o[i+34*int(a['shanten_down'])+a['deaka'],t]=1
        skip(68)
        a=max(candidates,key=lambda a:(not a['shanten_down'],a['num_required_tiles'],*priority(a['tile'])))
        one(a['deaka']);skip(1)
    else:
        skip(69)
        for t,n in candidates[0]['required']:o[i,t]=1
        skip(1)
    assert i==961
    scale=F(0) if maxev<1 else F(1)/maxev
    if candidates and candidates[0]['tenpai'] and candidates[0]['tenpai'][0]>0:
        for a in candidates if c['can_discard'] else candidates[:1]:
            idx=a['deaka'] if c['can_discard'] else slice(None)
            for t,(tp,wp,ev) in enumerate(zip(a['tenpai'],a['win'],a['ev'])):
                if tp<=0:break
                o[i+t,idx]=tp;o[i+17+t,idx]=wp;o[i+34+t,idx]=min(F(1),F(ev)*scale)
    skip(51);assert i==1012
    return o,m
def check_raw(row,s):
    es=row['events'];seat=row['seat'];start=next(e for e in es if e['type']=='start_kyoku')
    # Current fixture set has only initial deal, visible draw and discard.
    # Never silently treat later calls/riichi as if absent.
    assert {e['type'] for e in es}<={'start_game','start_kyoku','tsumo','dahai'}
    assert s['scores_relative']==[start['scores'][(seat+j)%4] for j in range(4)]
    assert s['oya_relative']==(start['oya']-seat)%4 and s['jikaze']==27+(seat-start['oya'])%4
    assert s['bakaze']==tid(start['bakaze']) and s['kyoku_zero_based']==start['kyoku']-1
    assert s['honba']==start['honba'] and s['kyotaku']==start['kyotaku']
    assert s['dora_indicators']==[tid(start['dora_marker'])]
    own=[tid(t) for t in start['tehais'][seat]]
    seen=own+[tid(start['dora_marker'])]
    hand=own.copy();rivers=[[] for _ in range(4)];draws=0;turn=0
    for e in es:
        if e['type']=='tsumo':
            draws+=1
            if e['actor']==seat:
                t=tid(e['pai']);hand.append(t);seen.append(t);turn+=1
            else:assert e['pai']=='?'
        if e['type']=='dahai':
            t=tid(e['pai']);rivers[(e['actor']-seat)%4].append(t)
            if e['actor']==seat:hand.remove(t)
            else:seen.append(t)
    assert s['turn']==turn and s['tiles_left']==70-draws
    assert s['tehai']==np.bincount([deaka(t) for t in hand],minlength=34).tolist()
    assert s['tiles_seen']==np.bincount([deaka(t) for t in seen],minlength=34).tolist()
    assert s['akas_in_hand']==[t in hand for t in (34,35,36)]
    assert s['akas_seen']==[t in seen for t in (34,35,36)]
    assert s['kawa_overview']==rivers
    for j,k in enumerate(s['kawa']):
        records=[v['sutehai'] for v in k if v is not None]
        events=[e for e in es if e['type']=='dahai' and (e['actor']-seat)%4==j]
        assert len(records)==len(events)
        for d,e in zip(records,events):
            assert tid(d['tile'])==tid(e['pai']) and d['is_tedashi']==(not e['tsumogiri']) and d['is_dora']==(deaka(e['pai'])==nxt(start['dora_marker'])) and not d['is_riichi']
    assert s['doras_owned']==[sum(deaka(t)==nxt(start['dora_marker']) or red(t) for t in hand),0,0,0]
    assert s['doras_seen']==sum(deaka(t)==nxt(start['dora_marker']) or red(t) for t in seen)
    assert not any(s['riichi_declared']) and not any(s['riichi_accepted'])
    assert not any(s['fuuro']) and not any(s['ankan'])
    # Tie order is absolute player id, as in original Rankings.
    assert s['rank_zero_based']==sum((v>start['scores'][seat] or v==start['scores'][seat] and j<seat) for j,v in enumerate(start['scores']))
def verify(path):
    p=subprocess.run([sys.executable,str(Path(__file__).with_name('s42-source-entry.py')),'replay',path],capture_output=True,text=True)
    if p.returncode:raise RuntimeError(p.stderr[-3000:])
    blocks=[]
    for l in p.stderr.splitlines():
        if l.startswith('S42_STATE '):blocks.append({'state':json.loads(l[10:])})
        elif l.startswith('S42_SP_INPUT '):blocks[-1]['sp_input']=json.loads(l[13:])
        elif l.startswith('S42_SP_OUTPUT '):blocks[-1]['sp_output']=json.loads(l[14:])
    rows=json.loads(Path('/tmp/s42-raw-replay.json').read_text());assert len(rows)==len(blocks)==101
    reg=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows']
    assert [r['channel'] for r in reg]==list(range(1012))
    hits=np.zeros(1012,np.int64);maxerr=np.zeros(1012);report=[]
    for row,b in zip(rows,blocks):
        s=b['state'];check_raw(row,s)
        a=np.array(row.pop('obs'),np.float32);o,m=encode(s,b.get('sp_output'))
        diff=np.abs(a-o);hits+=(a!=0).any(-1);maxerr=np.maximum(maxerr,diff.max(-1))
        bad=np.where(diff.max(-1)>2e-6)[0]
        assert not len(bad),(row['scene'],[(int(k),reg[k]['label'],float(diff[k].max())) for k in bad])
        assert np.array_equal(m,row['mask']),row['scene']
        row.update(b);row['max_error']=float(diff.max());report.append(row)
    result={'scope':'101 fictional early-turn observable histories. Every v4 encoder cell and 46 legal mask bits independently reconstructed from captured actual state and SP candidate operands. Raw event check limited to start_kyoku/tsumo/dahai; not full event coverage, no proof of arbitrary semantic attribution. Zero-only channels are explicitly listed; fallback SP branch and kan-select not covered.','decisions':len(rows),'scalar_checks':len(rows)*1012*34,'mask_checks':len(rows)*46,'max_error':float(maxerr.max()),'nonzero_channels':int((hits>0).sum()),'zero_only_channels':int((hits==0).sum()),'channel_audit':[dict(r,nonzero_decisions=int(hits[i]),max_error=float(maxerr[i])) for i,r in enumerate(reg)],'rows':report}
    Path('s42-full-encoder-report.json').write_text(json.dumps(result,allow_nan=False))
    print('S42_FULL_ENCODER_COMPLETE '+json.dumps({k:v for k,v in result.items() if k not in ('scope','channel_audit','rows')}),flush=True)
if __name__=='__main__':
    if sys.argv[1]=='patch':patch()
    else:verify(sys.argv[2])
