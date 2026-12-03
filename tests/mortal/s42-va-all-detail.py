"""Uniform source decomposition for EVERY encoder field and V/A target.
Read the already audited coefficient archive. Do not fit a model or change
the factorization. All group/subgroup/channel/cell totals are alternative
views of the SAME conditional algebra; no causal allocation of gate products.
"""
import hashlib,io,json,re,sys,zipfile
from pathlib import Path
import numpy as np
SHA='b5f53c2f4a1129ea3dc81980cc0dae625912cb97d211976d3454af5891b83962'
TILES=[f'{n}{s}' for s in 'mps' for n in range(1,10)]+list('ESWNPFC')
ACT=TILES+['5mr','5pr','5sr','reach','chi_low','chi_mid','chi_high','pon','kan','agari','ryukyoku','pass']
def descriptor(r,group):
    i=r['channel'];label=r['label'];parts=label.split('.')
    seat=re.match(r'relative_seat_([0-3])',parts[0])
    seat=int(seat.group(1)) if seat else 0 if parts[0]=='self' else None
    # Axis semantics are determined by the original encoder, never by
    # whether the current case happens to have all-zero or equal values.
    axis='tile_type'
    if i in range(4,7) or i in range(7,25) or i==27 or i in range(32,35) or i in range(717,723) or 854<=i<=859 or 861<=i<=870 or i in (872,873,878,879,880,881,882,883,884,887,888,889,890):
        axis='broadcast_scalar'
    if group in ('own_river','opponent_river'):
        tail=parts[-1]
        if tail in ('red','dora','tedashi','riichi_discard','red5m','red5p','red5s') and not tail.startswith('decayed'):
            axis='broadcast_scalar'
        else:axis='tile_type'
    if 723<=i<=750:axis='broadcast_scalar' if parts[-1].startswith('red5') else 'tile_type'
    if 751<=i<=834:axis='broadcast_scalar' if parts[-1]=='red' else 'tile_type'
    if 891<=i<=958:axis='required_tile_type'
    if i==959:axis='discard_tile_type'
    if i==960:axis='required_tile_type'
    if 961<=i<=1011:axis='discard_tile_or_no_discard_scalar'
    sub=[];source=[]
    if group=='hand':
        sub=['concealed_counts' if i<4 else 'red_five_flags'];source=['tehai','akas_in_hand']
    elif group=='scores':
        sub=[f'seat_{seat}',parts[-1]];source=['scores_relative','start_kyoku.scores','reach_accepted']
    elif group=='rank':
        sub=['own_rank'];source=['rank_zero_based','scores_relative','player_id']
    elif group=='round':
        sub=['round_number' if i<23 else 'overall_round_index'];source=['kyoku_zero_based','bakaze','start_kyoku']
    elif group in ('honba','kyotaku','winds','remaining_draws'):
        sub=[label];source={'honba':['honba','start_kyoku'],'kyotaku':['kyotaku','start_kyoku','reach_accepted'],'winds':['bakaze','jikaze','start_kyoku.oya','player_id'],'remaining_draws':['tiles_left','tsumo']}[group]
    elif group=='dora':
        sub=['indicators',parts[-1]] if i<=34 else [f'seat_{seat}','owned'] if i<=721 else ['unseen_dora']
        source=['dora_indicators','doras_owned','doras_seen','tehai','fuuro','ankan','tiles_seen']
    elif group in ('own_river','opponent_river'):
        assert seat is not None
        view=parts[1] if len(parts)>1 else 'unknown'
        if view in ('first','latest'):
            sub=[f'seat_{seat}',view,f'position_{int(parts[2])+1}',parts[3]]
        elif view.startswith('decayed'):
            sub=[f'seat_{seat}','decay',view]
        else:sub=[f'seat_{seat}',view,*parts[2:]]
        source=['kawa','kawa_overview','last_tedashis','riichi_sutehais','dahai','chi','pon','kan','reach']
    elif group=='melds':
        assert seat is not None
        sub=[f'seat_{seat}',*parts[1:]];source=['fuuro','ankan','chi','pon','daiminkan','kakan','ankan']
    elif group=='visible_tiles':
        sub=['visible_count_by_tile'];source=['tiles_seen','start_kyoku','tsumo','dahai','chi','pon','kan','dora']
    elif group=='riichi':
        sub=[f'seat_{seat}',parts[-1]];source=['riichi_declared','riichi_accepted','reach','reach_accepted']
    elif group in ('shanten','waits','furiten','own_riichi'):
        sub=[label];source={'shanten':['shanten','tehai','tehai_len_div3','shanten_lookup_tables'],'waits':['waits','tehai','tiles_seen','shanten'],'furiten':['furiten','waits','own_discards','passed_ron','riichi'],'own_riichi':['riichi_accepted','reach_accepted']}[group]
    elif group=='legal':
        if 874<=i<=877:sub=['discard_and_shape',label]
        elif 879<=i<=888:sub=['action_availability',label]
        elif 871<=i<=873:sub=['reaction_tile',label]
        else:sub=['other',label]
        source=['last_cans','tehai','shanten','waits','furiten','riichi','forbidden_tiles','last_kawa_tile','kan_candidates','tiles_left']
    elif group=='single_player_ev':
        sub=['max_ev',label];source=['sp_output','fallback','sp_input','original_SP_recursion']
    elif group=='single_player_required':
        if i<=958:
            candidate=(i-891)%34
            sub=['by_discard',TILES[candidate],'not_shanten_down' if i<925 else 'shanten_down']
        else:sub=[label]
        source=['sp_output.required','sp_input','original_SP_recursion']
    elif group=='single_player_table':
        quantity,turn=parts;sub=[quantity,turn]
        source=['sp_output.tenpai','sp_output.win','sp_output.ev','sp_input','original_SP_recursion','max_ev_scale']
    else:raise AssertionError((i,group,label))
    assert sub and source
    return {'channel':i,'label':label,'group':group,'path':[group,*sub],'axis':axis,'source_references':source}
def main(path):
    raw=Path(path).read_bytes();assert hashlib.sha256(raw).hexdigest()==SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rep=json.loads(z.read('s42-va-source-report.json'))
        arr=np.load(io.BytesIO(z.read('s42-va-source-coefficients.npz')),allow_pickle=False)
    registry=rep['registry'];groups=rep['groups']
    assert [r['channel'] for r in registry]==list(range(1012))
    owner={j:g for g,ix in groups.items() for j in ix}
    assert len(owner)==1012 and sum(map(len,groups.values()))==1012
    desc=[descriptor(r,owner[r['channel']]) for r in registry]
    # The channel is a distinct leaf even if two labels share a semantic path.
    partitions={}
    for d in desc:
        for k in range(1,len(d['path'])+1):
            key='/'.join(d['path'][:k]);partitions.setdefault(key,[]).append(d['channel'])
    pkeys=list(partitions)
    children={}
    for key in pkeys:
        if '/' in key:children.setdefault(key.rsplit('/',1)[0],[]).append(key)
    for key,ck in children.items():
        merged=[i for c in ck for i in partitions[c]]
        assert sorted(merged)==sorted(partitions[key]),(key,'hierarchy partition')
    out={};cases=[];maxerr=0.;maxhier=0.;targets=0
    for ei,e in enumerate(rep['cases']):
        X=arr[f'X_{ei}'];C=arr[f'C_{ei}'];O=arr[f'offsets_{ei}'];B=arr[f'head_bias_{ei}'];H=arr[f'raw_head_{ei}']
        assert X.shape==(1012,34) and C.shape==(47,1012,34) and O.shape[0]==47 and H.shape==B.shape==(47,)
        assert all(np.isfinite(v).all() for v in (X,C,O,B,H))
        rawrows=e['raw_rows'];assert len(rawrows)==47
        labels=[r['target'] for r in rawrows];expected=[r['actual'] for r in rawrows];T=[v for v in np.eye(47)]
        legal=[ACT.index(x) for x in e['legal_actions']]
        for r in e['derived_rows']:
            label=r['target']
            if label=='V':continue
            kind,name=label.split(':',1);a=ACT.index(name);assert a in legal and kind in ('centered_A','Q')
            v=np.zeros(47);v[a+1]=1;v[np.array(legal)+1]-=1/len(legal)
            if kind=='Q':v[0]=1
            labels.append(label);expected.append(r['actual']);T.append(v)
        ga,gb=e['gap']['target'].split(':',1)[1].split('-')
        v=np.zeros(47);v[ACT.index(ga)+1]=1;v[ACT.index(gb)+1]=-1
        labels.append(e['gap']['target']);expected.append(e['gap']['actual']);T.append(v)
        T=np.array(T);expected=np.array(expected);n=len(labels);targets+=n
        assert n==47+2*len(legal)+1 and len(set(labels))==n
        cell=(T@C.reshape(47,-1)).reshape(n,1012,34)*X
        channel=cell.sum(-1);offs=T@O;bias=T@B
        total=channel.sum(-1)+offs.sum(-1)+bias
        err=float(np.max(np.abs(total-expected)));maxerr=max(maxerr,err)
        assert err<=1e-8
        assert np.max(np.abs(T@H-expected))<=1e-8
        hier=np.stack([channel[:,ix].sum(-1) for ix in partitions.values()],axis=1)
        lookup={k:i for i,k in enumerate(pkeys)}
        for key,ck in children.items():
            err=float(np.max(np.abs(hier[:,lookup[key]]-hier[:,[lookup[c] for c in ck]].sum(1))))
            maxhier=max(maxhier,err);assert err<=1e-8
        assert np.max(np.abs(hier[:,[lookup[k] for k in groups]].sum(1)-channel.sum(1)))<=1e-8
        prev={r['target']:r for r in rawrows+e['derived_rows']+[e['gap']]}
        for j,label in enumerate(labels):
            r=prev[label]
            for k in groups:assert abs(hier[j,lookup[k]]-r['group_terms'][k])<=1e-8
            assert abs(offs[j].sum()-r['gate_dependent_layer_offset'])<=1e-8
            assert abs(bias[j]-r['head_bias'])<=1e-8
        can_discard=bool(e['state']['last_cans']['can_discard'])
        # Verify shared input rows really are broadcast; don't label their
        # internal coordinates as physical tiles. Keep all underlying terms.
        for d in desc:
            if d['axis']=='broadcast_scalar' or (d['axis']=='discard_tile_or_no_discard_scalar' and not can_discard):
                xx=X[d['channel']];assert np.all(xx==xx[0]),(ei,d,xx.tolist())
        out[f'input_{ei}']=X;out[f'cell_terms_{ei}']=cell;out[f'channel_terms_{ei}']=channel;out[f'hierarchy_terms_{ei}']=hier;out[f'offset_terms_{ei}']=offs;out[f'head_bias_{ei}']=bias;out[f'targets_{ei}']=expected
        cases.append({'index':e['index'],'scene':e['scene'],'targets':labels,'actual':expected.tolist(),'can_discard':can_discard,'offset_nodes':e['offset_nodes'],'gate_expression_nodes':e['gate_expression_nodes'],'source_events':e['source_events'],'state':e['state'],'sp_input':e['sp_input'],'sp_output':e['sp_output'],'fallback':e['fallback'],'max_closure':float(np.max(np.abs(total-expected)))})
        # Compact audit summary for every group, rather than cherry-picking
        # just the largest ones. All other terms available in arrays.
        k=n-1;brief={'scene':e['scene'],'index':e['index'],'gap':float(expected[k]),'all_group_terms':{g:float(hier[k,lookup[g]]) for g in groups},'subgroups':{p:float(hier[k,lookup[p]]) for p in pkeys if p.count('/')==1},'target_count':n}
        print('S42_VA_ALL_DETAIL_CASE '+json.dumps(brief,allow_nan=False),flush=True)
    np.savez_compressed('s42-va-all-detail-terms.npz',**out)
    summary={'cases':len(cases),'targets_including_gaps':targets,'groups':len(groups),'hierarchy_nodes':len(partitions),'channels':len(desc),'cells_per_target':1012*34,'cell_terms_checked':targets*1012*34,'max_closure':maxerr,'max_hierarchy_error':maxhier,'archive_verified':True}
    result={'schema':'s42-va-all-detail-v1','scope':'Same six fictional decisions. Full uniform conditional algebra for every V/raw A/legal centered A/Q/gap; all 1012 channels and all 34408 coordinates, all layer offsets. Hierarchy is a descriptive partition of original encoder terms, not independent causal effects. Source references identify actual state/SP boundaries, not exhaustive individual raw-event dependencies. Gate/offset dependency expressions remain in the verified original V/A report and coefficient archive. Broadcast rows are shared variables, not 34 separate tile facts. No new simulation or learned model.','source_archive_sha256':SHA,'groups':groups,'hierarchy_keys':pkeys,'hierarchy_channels':partitions,'channels':desc,'tile_coordinate_order':TILES,'cases':cases,'summary':summary}
    Path('s42-va-all-detail-report.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False))
    print('S42_VA_ALL_DETAIL_COMPLETE '+json.dumps(summary),flush=True)
if __name__=='__main__':main(sys.argv[1])
