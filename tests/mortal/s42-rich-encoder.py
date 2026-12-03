"""Full encoder and visible event ledger on legal fictional middle/late rounds.
Use original native/WASM parity, independent reconstruction of every cell,
and actual SP fallback operands. No new learned evaluation.
"""
import importlib.util,json,sys,subprocess,hashlib
from pathlib import Path
import numpy as np
p=Path(__file__).with_name('s42-full-encoder.py')
spec=importlib.util.spec_from_file_location('full',p);full=importlib.util.module_from_spec(spec);spec.loader.exec_module(full)
entry=full.entry
tid,deaka,red,nxt,priority=full.tid,full.deaka,full.red,full.nxt,full.priority
WIDTH=1012*34*4+46
def patch():
    full.patch()
    p=entry.ROOT/'libriichi/src/state/obs_repr.rs';s=p.read_text()
    needle='                self.encode_ev(min_tsumo_agari);'
    assert s.count(needle)==1
    s=s.replace(needle,'                eprintln!("S42_SP_FALLBACK {}", min_tsumo_agari);\n'+needle)
    p.write_text(s)
def encode(s,candidates,fallback):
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
    if candidates is None:
        assert fallback is not None
        v=F(fallback);fill(min(F(100000),max(F(0),v))/F(100000));fill(min(F(30000),max(F(0),v))/F(30000))
        skip(121);assert i==1012
        return o,m
    assert fallback is None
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

def check_raw(scene,end,s):
    es=scene['events'][:end+1];seat=scene['seat'];start=next(e for e in es if e['type']=='start_kyoku')
    assert {e['type'] for e in es}<={'start_game','start_kyoku','tsumo','dahai','chi','pon','daiminkan','ankan','kakan','dora','reach','reach_accepted'}
    scores=start['scores'].copy();kyotaku=start['kyotaku'];doras=[tid(start['dora_marker'])]
    hand=[tid(t) for t in start['tehais'][seat]];seen=hand.copy()+doras.copy()
    assert all(h==['?']*13 for p,h in enumerate(start['tehais']) if p!=seat)
    rivers=[[] for _ in range(4)];melds=[[] for _ in range(4)];closed=[[] for _ in range(4)]
    declared=[False]*4;accepted=[False]*4;last_tedashi=[None]*4;riichi_discard=[None]*4
    discard_records=[[] for _ in range(4)]
    draws=0;turn=0
    for e in es:
        k=e['type'];actor=e.get('actor');j=(actor-seat)%4 if actor is not None else None
        if k=='tsumo':
            draws+=1
            if j==0:
                t=tid(e['pai']);hand.append(t);seen.append(t);turn+=1
            else:assert e['pai']=='?'
        elif k=='dahai':
            t=tid(e['pai']);rivers[j].append(t)
            if j==0:hand.remove(t)
            else:seen.append(t)
            rec={'tile':t,'is_tedashi':not e['tsumogiri'],'is_dora':any(deaka(t)==nxt(d) for d in doras),'is_riichi':declared[j] and not accepted[j]}
            discard_records[j].append(rec)
            if rec['is_tedashi']:last_tedashi[j]=rec
            if rec['is_riichi']:riichi_discard[j]=rec
        elif k in ('chi','pon','daiminkan','ankan'):
            consumed=[tid(t) for t in e['consumed']]
            if j==0:
                for t in consumed:hand.remove(t)
            else:seen+=consumed
            if k=='ankan':closed[j].append(consumed)
            else:melds[j].append(consumed+[tid(e['pai'])])
        elif k=='kakan':
            t=tid(e['pai'])
            if j==0:hand.remove(t)
            else:seen.append(t)
            for a in melds[j]:
                if deaka(a[0])==deaka(t):
                    a.append(t);break
            else:raise AssertionError('kakan without meld')
        elif k=='dora':
            t=tid(e['dora_marker']);doras.append(t);seen.append(t)
        elif k=='reach':declared[j]=True
        elif k=='reach_accepted':
            accepted[j]=True;scores[actor]-=1000;kyotaku+=1
    def counts(ts):return np.bincount([deaka(t) for t in ts],minlength=34).tolist()
    assert s['scores_relative']==[scores[(seat+j)%4] for j in range(4)]
    assert s['rank_zero_based']==sum(v>scores[seat] or v==scores[seat] and j<seat for j,v in enumerate(scores))
    assert s['oya_relative']==(start['oya']-seat)%4 and s['jikaze']==27+(seat-start['oya'])%4
    assert s['kyoku_zero_based']==start['kyoku']-1 and s['bakaze']==tid(start['bakaze'])
    assert s['honba']==start['honba'] and s['kyotaku']==kyotaku
    assert s['turn']==turn and s['tiles_left']==70-draws
    assert s['tehai']==counts(hand) and s['tiles_seen']==counts(seen)
    assert max(counts(seen))<=4
    assert s['akas_in_hand']==[t in hand for t in (34,35,36)] and s['akas_seen']==[t in seen for t in (34,35,36)]
    assert s['dora_indicators']==doras and s['kawa_overview']==rivers
    assert s['fuuro']==melds and s['ankan']==[[deaka(a[0]) for a in group] for group in closed]
    assert s['riichi_declared']==declared and s['riichi_accepted']==accepted
    def dcount(ts):return sum(sum(deaka(t)==nxt(d) for d in doras)+int(red(t)) for t in ts)
    assert s['doras_seen']==dcount(seen)
    assert s['doras_owned']==[dcount((hand if j==0 else [])+[t for a in melds[j]+closed[j] for t in a]) for j in range(4)]
    def normalize(r):return None if r is None else {**r,'tile':tid(r['tile'])}
    # Start_kyoku resets last_tedashis but the source does not reset
    # riichi_sutehais; each new seat/round replay uses a new PlayerState.
    assert [normalize(r) for r in s['last_tedashis']]==last_tedashi
    assert [normalize(r) for r in s['riichi_sutehais']]==riichi_discard
    for j,k in enumerate(s['kawa']):
        assert [normalize(v['sutehai']) for v in k if v is not None]==discard_records[j]
    return {'turn':turn,'open_melds':sum(map(len,melds)),'closed_kans':sum(map(len,closed)),'riichi':sum(accepted),'dora_indicators':len(doras),'draws':draws}
def replay(path):
    from libriichi.state import PlayerState
    raw=np.memmap('/tmp/s42-rich-obs.bin',dtype=np.uint8,mode='r').reshape(-1,WIDTH)
    native=np.memmap('/tmp/s42-rich-native.bin',dtype=np.uint8,mode='w+',shape=raw.shape)
    n=0
    for sc in json.loads(Path(path).read_text()):
        st=PlayerState(sc['seat']);eligible=set(sc['decisions']);selected={d['eventIndex']:d['index'] for d in sc['selected']}
        for i,e in enumerate(sc['events']):
            a=st.update(json.dumps(e))
            assert bool(a.can_act)==(i in eligible),(sc['name'],i,e['type'])
            if i not in selected:continue
            k=selected[i];o,m=st.encode_obs(4,False)
            bo=raw[k,:1012*34*4].view('<f4').reshape(1012,34);bm=raw[k,-46:].astype(bool)
            # Preserve both outputs. Report all differences, never silently substitute WASM.
            o=np.asarray(o,dtype='<f4');m=np.asarray(m,dtype=np.uint8)
            native[k,:1012*34*4]=o.ravel().view(np.uint8)
            native[k,-46:]=m
            if not np.array_equal(o,bo) or not np.array_equal(m,bm):
                delta=np.abs(o-bo)
                ix=np.argwhere(delta!=0)
                top=sorted(ix.tolist(),key=lambda t:float(delta[tuple(t)]),reverse=True)[:12]
                print('S42_NATIVE_WASM_DIFF '+json.dumps({'index':k,'scene':sc['name'],'eventIndex':i,'max_error':float(delta.max()),'cells':len(ix),'mask_diff':np.flatnonzero(m!=bm).tolist(),'top':[{'channel':a,'tile':b,'native':float(o[a,b]),'wasm':float(bo[a,b])} for a,b in top]}),file=sys.stderr,flush=True)
            print('S42_RICH_INDEX '+str(k),file=sys.stderr,flush=True);n+=1
    assert n==len(raw)
    native.flush()
def verify(path):
    p=subprocess.run([sys.executable,__file__,'replay',path],capture_output=True,text=True)
    if p.returncode:raise RuntimeError(p.stderr[-4000:])
    blocks={};cur=None;parity_diffs=[]
    for l in p.stderr.splitlines():
        if l.startswith('S42_NATIVE_WASM_DIFF '):parity_diffs.append(json.loads(l[len('S42_NATIVE_WASM_DIFF '):]))
        elif l.startswith('S42_STATE '):cur={'state':json.loads(l[10:])}
        elif l.startswith('S42_SP_INPUT '):cur['sp_input']=json.loads(l[13:])
        elif l.startswith('S42_SP_OUTPUT '):cur['sp_output']=json.loads(l[14:])
        elif l.startswith('S42_SP_FALLBACK '):cur['fallback']=float(l[16:])
        elif l.startswith('S42_RICH_INDEX '):
            k=int(l[15:]);assert k not in blocks and cur is not None;blocks[k]=cur;cur=None
    raw=np.memmap('/tmp/s42-rich-obs.bin',dtype=np.uint8,mode='r').reshape(-1,WIDTH)
    native=np.memmap('/tmp/s42-rich-native.bin',dtype=np.uint8,mode='r').reshape(-1,WIDTH)
    assert len(blocks)==len(raw)==len(native)>100
    hits=np.zeros(1012,np.int64);maxerr=np.zeros(1012);mask_hits=np.zeros(46,np.int64)
    counters={'turn':0,'open_melds':0,'closed_kans':0,'riichi':0,'dora_indicators':0,'draws':0};types={};fallback=0;examples=[];n=0
    reg=json.loads(Path(__file__).with_name('s42-obs-v4-channel-map.json').read_text())['rows']
    errors=[];raw_pass=0;encoder_pass=0;wasm_max=np.zeros(1012);wasm_bad_cells=0;wasm_mask_diffs=0
    for sc in json.loads(Path(path).read_text()):
        for d in sc['selected']:
            k=d['index'];i=d['eventIndex'];b=blocks[k];s=b['state']
            a=native[k,:1012*34*4].view('<f4').reshape(1012,34);m=native[k,-46:].astype(bool)
            w=raw[k,:1012*34*4].view('<f4').reshape(1012,34);wm=raw[k,-46:].astype(bool)
            wd=np.abs(a-w);wasm_max=np.maximum(wasm_max,wd.max(-1));wasm_bad_cells+=int(np.count_nonzero(wd));wasm_mask_diffs+=int(np.count_nonzero(m!=wm))
            hits+=(a!=0).any(-1);mask_hits+=m;n+=1
            raw_stats=None
            try:
                raw_stats=check_raw(sc,i,s);raw_pass+=1
            except Exception as e:
                import traceback
                errors.append({'kind':'raw','scene':sc['name'],'eventIndex':i,'error':str(e),'traceback':traceback.format_exc()[-1200:]})
            try:
                o,om=encode(s,b.get('sp_output'),b.get('fallback'))
                diff=np.abs(a-o);maxerr=np.maximum(maxerr,diff.max(-1));bad=np.where(diff.max(-1)>2e-6)[0]
                if len(bad) or not np.array_equal(om,m):
                    errors.append({'kind':'encoder','scene':sc['name'],'eventIndex':i,'channels':[(int(j),reg[j].get('label',str(j)),float(diff[j].max())) for j in bad],'mask_diff':np.flatnonzero(om!=m).tolist()})
                else:encoder_pass+=1
            except Exception as e:
                import traceback
                errors.append({'kind':'encoder_exception','scene':sc['name'],'eventIndex':i,'error':str(e),'traceback':traceback.format_exc()[-1200:]})
            if raw_stats is not None:
                for key,val in raw_stats.items():counters[key]=max(counters[key],val)
            typ=sc['events'][i]['type'];types[typ]=types.get(typ,0)+1
            fallback+=int('fallback' in b)
            if raw_stats is not None and len(examples)<6 and (raw_stats['riichi'] or raw_stats['open_melds']) and raw_stats['draws']>=32:
                examples.append({'scene':sc['name'],'seat':sc['seat'],'events':sc['events'][:i+1],'state':s,'sp_input':b.get('sp_input'),'sp_output':b.get('sp_output'),'fallback':b.get('fallback'),'mask':m.tolist(),'native_wasm_max_error':float(wd.max())})
    assert n==len(blocks)
    result={'scope':'Fictional legal arena histories, sampled every fifth eligible decision plus rare actions. Independently reconstruct all v4 encoder cells and normal action mask from actual native state and SP boundary operands. Raw visible event ledger independently verifies hand, visible counts, scores, rank, round, rivers, melds, dora, riichi. Does not independently reconstruct every derived legal/shanten/wait rule; kan-selection secondary mask is not covered. No private data.','decisions':n,'scalar_checks':n*1012*34,'mask_checks':n*46,'max_error':float(maxerr.max()),'nonzero_channels':int((hits>0).sum()),'zero_only_channels':int((hits==0).sum()),'fallbacks':fallback,'max_observed':counters,'decision_event_types':types,'nonzero_mask_bits':int((mask_hits>0).sum()),'channel_audit':[dict(r,nonzero_decisions=int(hits[j]),max_error=float(maxerr[j])) for j,r in enumerate(reg)],'mask_hits':mask_hits.tolist(),'examples':examples}
    result.update(raw_pass=raw_pass,encoder_pass=encoder_pass,native_wasm_exact_decisions=n-len(parity_diffs),native_wasm_diff_decisions=len(parity_diffs),native_wasm_max_error=float(wasm_max.max()),native_wasm_differing_cells=wasm_bad_cells,native_wasm_mask_diffs=wasm_mask_diffs,native_wasm_channel_max=wasm_max.tolist(),native_wasm_diffs=parity_diffs,errors=errors)
    result['status']='PASS' if not errors and not parity_diffs else 'DIAGNOSTIC_FAIL'
    Path('s42-rich-encoder-report.json').write_text(json.dumps(result,allow_nan=False))
    print('S42_RICH_ENCODER_COMPLETE '+json.dumps({k:v for k,v in result.items() if k not in ('scope','channel_audit','examples','native_wasm_channel_max','native_wasm_diffs','errors')}),flush=True)
    print('S42_RICH_PARITY_CHANNELS '+json.dumps([(int(i),float(wasm_max[i])) for i in np.flatnonzero(wasm_max)]),flush=True)
    print('S42_RICH_PARITY_EXAMPLES '+json.dumps(parity_diffs[:5]),flush=True)
    print('S42_RICH_ERROR_EXAMPLES '+json.dumps(errors[:8]),flush=True)
    print('S42_RICH_ERROR_COUNTS '+json.dumps({k:sum(e['kind']==k for e in errors) for k in sorted(set(e['kind'] for e in errors))}),flush=True)
    print('S42_RICH_ZERO_CHANNELS '+json.dumps([int(i) for i in np.flatnonzero(hits==0)]),flush=True)
    if result['status']!='PASS':raise SystemExit(1)
if __name__=='__main__':
    if sys.argv[1]=='patch':patch()
    elif sys.argv[1]=='replay':replay(sys.argv[2])
    else:verify(sys.argv[2])
