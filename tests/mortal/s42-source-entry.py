"""Instrument pinned native Mortal at the actual state->encoder and SP calculator
boundaries. Fictional public events only. No edits to numeric computation.
The next stage will trace SP recursion and remaining derived state rules.
"""
import base64,hashlib,json,os,subprocess,sys
from pathlib import Path
import numpy as np
ROOT=Path(os.environ.get('MORTAL_SOURCE','/tmp/Mortal'))
STATE=r'''
        if self.version == 4 {
            eprintln!("S42_STATE {}", serde_json::json!({
                "player_id":state.player_id,"oya_relative":state.oya,"kyoku_zero_based":state.kyoku,
                "honba":state.honba,"kyotaku":state.kyotaku,"bakaze":state.bakaze.as_usize(),"jikaze":state.jikaze.as_usize(),
                "scores_relative":state.scores,"rank_zero_based":state.rank,"turn":state.at_turn,"tiles_left":state.tiles_left,
                "tehai":state.tehai.to_vec(),"akas_in_hand":state.akas_in_hand,"tiles_seen":state.tiles_seen.to_vec(),
                "akas_seen":state.akas_seen,"dora_indicators":state.dora_indicators.iter().map(|t|t.as_usize()).collect::<Vec<_>>(),
                "doras_owned":state.doras_owned,"doras_seen":state.doras_seen,"waits":state.waits.to_vec(),
                "shanten":state.shanten,"real_time_shanten":state.real_time_shanten(),"furiten":state.at_furiten,
                "riichi_declared":state.riichi_declared,"riichi_accepted":state.riichi_accepted,
                "kawa":state.kawa.iter().map(|k| k.iter().collect::<Vec<_>>()).collect::<Vec<_>>(),
                "kawa_overview":state.kawa_overview.iter().map(|k|k.iter().map(|t|t.as_usize()).collect::<Vec<_>>()).collect::<Vec<_>>(),
                "fuuro":state.fuuro_overview.iter().map(|p|p.iter().map(|m|m.iter().map(|t|t.as_usize()).collect::<Vec<_>>()).collect::<Vec<_>>()).collect::<Vec<_>>(),
                "ankan":state.ankan_overview.iter().map(|p|p.iter().map(|t|t.as_usize()).collect::<Vec<_>>()).collect::<Vec<_>>(),
                "last_tedashis":state.last_tedashis,"riichi_sutehais":state.riichi_sutehais,
                "keep_shanten_discards":state.keep_shanten_discards.to_vec(),"next_shanten_discards":state.next_shanten_discards.to_vec(),
                "last_cans":state.last_cans,"at_kan_select":self.at_kan_select,
                "last_self_tsumo":state.last_self_tsumo.map(|t|t.as_usize()),"last_kawa_tile":state.last_kawa_tile.map(|t|t.as_usize()),
                "ankan_candidates":state.ankan_candidates.iter().map(|t|t.as_usize()).collect::<Vec<_>>(),
                "kakan_candidates":state.kakan_candidates.iter().map(|t|t.as_usize()).collect::<Vec<_>>()
            }));
        }
'''
SP_INPUT=r'''
        eprintln!("S42_SP_INPUT {}", serde_json::json!({
            "tehai":init_state.tehai.to_vec(),"akas_in_hand":init_state.akas_in_hand,
            "tiles_seen":init_state.tiles_seen.to_vec(),"akas_seen":init_state.akas_seen,
            "can_discard":can_discard,"tsumos_left":tsumos_left,"cur_shanten":cur_shanten,
            "config":{"tehai_len_div3":sp_calc.tehai_len_div3,"is_menzen":sp_calc.is_menzen,
                "chis":sp_calc.chis,"pons":sp_calc.pons,"minkans":sp_calc.minkans,"ankans":sp_calc.ankans,
                "bakaze":sp_calc.bakaze,"jikaze":sp_calc.jikaze,"num_doras_in_fuuro":sp_calc.num_doras_in_fuuro,
                "prefer_riichi":sp_calc.prefer_riichi,"calc_double_riichi":sp_calc.calc_double_riichi,
                "calc_haitei":sp_calc.calc_haitei,"sort_result":sp_calc.sort_result,
                "maximize_win_prob":sp_calc.maximize_win_prob,"calc_tegawari":sp_calc.calc_tegawari,
                "calc_shanten_down":sp_calc.calc_shanten_down,
                "dora_indicators":sp_calc.dora_indicators.iter().map(|t|t.as_usize()).collect::<Vec<_>>()}
        }));
'''
SP_OUTPUT=r'''
        eprintln!("S42_SP_OUTPUT {}", serde_json::json!(max_ev_table.iter().map(|c|serde_json::json!({
            "tile":c.tile.as_usize(),"deaka":c.tile.deaka().as_usize(),"shanten_down":c.shanten_down,
            "required":c.required_tiles.iter().map(|r|serde_json::json!([r.tile.deaka().as_usize(),r.count])).collect::<Vec<_>>(),
            "num_required_tiles":c.num_required_tiles,"tenpai":c.tenpai_probs.to_vec(),
            "win":c.win_probs.to_vec(),"ev":c.exp_values.to_vec()
        })).collect::<Vec<_>>()));
'''
def patch():
    files=[('libriichi/src/state/obs_repr.rs','998917f1755424771a51fc9507c5864b54dd6545',[('        let cans = state.last_cans;',STATE)]),('libriichi/src/state/agent_helper.rs','127029eb958e8007ae2c8ac5fd1533d2e5b31245',[('        let mut max_ev_table = sp_calc.calc(init_state, can_discard, tsumos_left, cur_shanten)?;',SP_INPUT),('        Ok(SinglePlayerTables { max_ev_table })',SP_OUTPUT)])]
    for rel,sha,edits in files:
        p=ROOT/rel
        assert subprocess.check_output(['git','hash-object',str(p)],text=True).strip()==sha
        s=p.read_text()
        for needle,insert in edits:
            assert s.count(needle)==1
            s=s.replace(needle,insert+needle)
        p.write_text(s)
    print('S42_SOURCE_INSTRUMENTATION_READY',flush=True)
def replay(path):
    from libriichi.state import PlayerState
    rows=[]
    for case in json.loads(Path(path).read_text()):
        st=PlayerState(case['seat']);expected={d['eventIndex']:d for d in case['decisions']}
        for i,e in enumerate(case['events']):
            a=st.update(json.dumps(e));assert bool(a.can_act)==(i in expected)
            if not a.can_act:continue
            o,m=st.encode_obs(4,False);o=np.asarray(o,np.float32);m=np.asarray(m,bool)
            raw=base64.b64decode(expected[i]['raw'])
            assert np.array_equal(o,np.frombuffer(raw[:1012*34*4],'<f4').reshape(1012,34))
            assert np.array_equal(m,np.frombuffer(raw[1012*34*4:],np.uint8).astype(bool))
            rows.append({'scene':case['name'],'seat':case['seat'],'events':case['events'][:i+1],'obs':o.tolist(),'mask':m.tolist()})
    Path('/tmp/s42-raw-replay.json').write_text(json.dumps(rows))
def verify(path):
    p=subprocess.run([sys.executable,__file__,'replay',path],capture_output=True,text=True)
    if p.returncode:raise RuntimeError(p.stderr[-2000:])
    blocks=[]
    for line in p.stderr.splitlines():
        if line.startswith('S42_STATE '):blocks.append({'state':json.loads(line[10:])})
        elif line.startswith('S42_SP_INPUT '):blocks[-1]['sp_input']=json.loads(line[13:])
        elif line.startswith('S42_SP_OUTPUT '):blocks[-1]['sp_output']=json.loads(line[14:])
    rows=json.loads(Path('/tmp/s42-raw-replay.json').read_text());assert len(rows)==len(blocks)==100
    errors=[];sp_success=0
    for row,b in zip(rows,blocks):
        s=b['state'];o=np.array(row.pop('obs'),np.float32)
        start=next(e for e in row['events'] if e['type']=='start_kyoku')
        assert s['player_id']==row['seat'] and s['scores_relative']==[start['scores'][(row['seat']+i)%4] for i in range(4)]
        assert s['kyoku_zero_based']==start['kyoku']-1 and s['honba']==start['honba'] and s['kyotaku']==start['kyotaku']
        assert s['tiles_left']==70-sum(e['type']=='tsumo' for e in row['events'])
        tiles=[f'{n}{suit}' for suit in 'mps' for n in range(1,10)]+list('ESWNPFC')
        hand=np.zeros(34,int)
        for tile in start['tehais'][row['seat']]+[e['pai'] for e in row['events'] if e['type']=='tsumo' and e['actor']==row['seat']]:hand[tiles.index(tile.replace('r',''))]+=1
        assert hand.tolist()==s['tehai']
        checks={}
        def ck(label,actual,expected):
            err=float(np.max(np.abs(np.asarray(actual,np.float32)-np.asarray(expected,np.float32))))
            assert err<=2e-6,(label,err)
            checks[label]=err
        for j in range(4):ck('hand_'+str(j),o[j],hand>j)
        for j in range(3):ck('red_'+str(j),o[4+j],s['akas_in_hand'][j])
        for j,score in enumerate(s['scores_relative']):
            ck('score100k_'+str(j),o[7+2*j],max(0,min(100000,score))/100000)
            ck('score30k_'+str(j),o[8+2*j],max(0,min(30000,score))/30000)
        for j in range(4):
            ck('rank_'+str(j),o[15+j],s['rank_zero_based']==j)
            ck('kyoku_'+str(j),o[19+j],s['kyoku_zero_based']==j)
        ck('honba',o[23],min(10,s['honba'])/10);ck('kyotaku',o[24],min(10,s['kyotaku'])/10)
        ck('bakaze',o[25],np.arange(34)==s['bakaze']);ck('jikaze',o[26],np.arange(34)==s['jikaze'])
        ck('wall',o[717],s['tiles_left']/69);ck('seen',o[835],np.array(s['tiles_seen'])/4)
        ck('waits',o[860],s['waits']);ck('furiten',o[861],s['furiten'])
        for j in range(7):ck('shanten_'+str(j),o[862+j],min(6,s['shanten'])==j)
        if 'sp_output' in b:
            sp_success+=1;inp=b['sp_input'];cand=b['sp_output']
            assert inp['tiles_seen']==s['tiles_seen'] and inp['akas_seen']==s['akas_seen']
            assert inp['tehai']==s['tehai'] and inp['cur_shanten']==s['real_time_shanten']
            maxev=cand[0]['ev'][0] if cand and cand[0]['ev'] else 0
            ck('max_ev100k',o[889],min(100000,maxev)/100000);ck('max_ev30k',o[890],min(30000,maxev)/30000)
            table=np.zeros((51,34),np.float32)
            if cand and cand[0]['tenpai'] and cand[0]['tenpai'][0]>0:
                for c in cand if s['last_cans']['can_discard'] else cand[:1]:
                    for t,(tp,wp,ev) in enumerate(zip(c['tenpai'],c['win'],c['ev'])):
                        if tp<=0:break
                        idx=c['deaka'] if s['last_cans']['can_discard'] else slice(None)
                        table[t,idx]=tp;table[t+17,idx]=wp;table[t+34,idx]=min(1,ev/maxev) if maxev>=1 else 0
            ck('sp_probability_ev_table',o[961:1012],table)
        row.update(b);row['checks']=checks;errors.extend(checks.values())
    report={'scope':'100 fictional event histories, actual native state and SP calculator input/output instrumentation, complete observation and mask parity to deployed WASM, independent reconstruction of selected encoding formulas only. Not complete SP recursive or all channel provenance yet.','decisions':len(rows),'sp_success':sp_success,'scalar_group_checks':len(errors),'max_error':max(errors),'rows':rows}
    Path('s42-source-entry-report.json').write_text(json.dumps(report,allow_nan=False))
    print('S42_SOURCE_ENTRY_COMPLETE '+json.dumps({k:report[k] for k in ('decisions','sp_success','scalar_group_checks','max_error')}),flush=True)
if __name__=='__main__':
    mode=sys.argv[1]
    if mode=='patch':patch()
    elif mode=='replay':replay(sys.argv[2])
    else:verify(sys.argv[2])
