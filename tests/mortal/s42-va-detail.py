"""Audit saved V/A source factorization, split existing terms by actual
input channel, tile coordinate, and river owner. No new allocation or inference.
"""
import hashlib,io,json,math,re,sys,zipfile
from pathlib import Path
import numpy as np
SHA='b5f53c2f4a1129ea3dc81980cc0dae625912cb97d211976d3454af5891b83962'
TILES=[f'{n}{s}' for s in 'mps' for n in range(1,10)]+list('ESWNPFC')
ACT=TILES+['5mr','5pr','5sr','reach','chi_low','chi_mid','chi_high','pon','kan','agari','ryukyoku','pass']
def main(path):
    raw=Path(path).read_bytes();assert hashlib.sha256(raw).hexdigest()==SHA
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rep=json.loads(z.read('s42-va-source-report.json'))
        arr=np.load(io.BytesIO(z.read('s42-va-source-coefficients.npz')),allow_pickle=False)
    assert rep['summary']['cases']==len(rep['cases'])==6
    registry=rep['registry'];groups=rep['groups']
    assert [r['channel'] for r in registry]==list(range(1012))
    assert sorted(j for ix in groups.values() for j in ix)==list(range(1012))
    records=[];worst=0.
    for i,e in enumerate(rep['cases']):
        X=arr[f'X_{i}'];C=arr[f'C_{i}'];O=arr[f'offsets_{i}'];B=arr[f'head_bias_{i}'];H=arr[f'raw_head_{i}']
        assert X.shape==(1012,34) and C.shape==(47,1012,34) and O.shape[0]==47 and B.shape==H.shape==(47,)
        assert all(np.isfinite(a).all() for a in (X,C,O,B,H))
        prod=C*X
        totals=prod.sum((1,2))+O.sum(1)+B
        err=float(np.max(np.abs(totals-H)));worst=max(worst,err);assert err<=1e-8
        for name,ix in groups.items():
            expected=np.array([r['group_terms'][name] for r in e['raw_rows']])
            err=float(np.max(np.abs(prod[:,ix,:].sum((1,2))-expected)));worst=max(worst,err);assert err<=1e-8
        label=e['gap']['target'].split(':',1)[1];ta,tb=label.split('-');a,b=ACT.index(ta)+1,ACT.index(tb)+1
        W=C[a]-C[b];D=W*X
        assert abs(D.sum()+O[a].sum()-O[b].sum()+B[a]-B[b]-e['gap']['actual'])<=1e-8
        # A source tile coordinate is not an independently variable fact.
        # Repeated encodings and gate effects remain in the same original DAG.
        bytile=[]
        for t,tile in enumerate(TILES):
            bytile.append({'tile':tile,'visible_count':int(round(X[835,t]*4)),
                'visible_input':float(X[835,t]),'V_visible_term':float(prod[0,835,t]),
                'A_first_visible_term':float(prod[a,835,t]),'A_second_visible_term':float(prod[b,835,t]),
                'gap_visible_term':float(D[835,t])})
        byriver=[]
        for seat in (1,2,3):
            ix=[r['channel'] for r in registry if r['group']=='opponent_river' and r['label'].startswith(f'relative_seat_{seat}.')]
            assert ix
            details=[]
            for kind in ('first','recent','decayed','river_overview','last_tedashi','riichi_discard'):
                jj=[j for j in ix if registry[j]['label'].split('.',1)[1].startswith(kind)]
                if jj:details.append({'kind':kind,'channels':len(jj),'gap_term':float(D[jj,:].sum())})
            byriver.append({'relative_seat':seat,'channels':len(ix),'V':float(prod[0,ix,:].sum()),'A_first':float(prod[a,ix,:].sum()),'A_second':float(prod[b,ix,:].sum()),'gap_term':float(D[ix,:].sum()),'tile_coordinate_terms':dict(zip(TILES,map(float,D[ix,:].sum(0)))),'subgroups':details})
        assert sum(r['channels'] for r in byriver)==len(groups['opponent_river'])
        assert abs(sum(r['gap_term'] for r in byriver)-e['gap']['group_terms']['opponent_river'])<=1e-8
        assert abs(sum(r['gap_visible_term'] for r in bytile)-e['gap']['group_terms']['visible_tiles'])<=1e-8
        items=[]
        for j,t in np.argwhere(X!=0):
            items.append({'channel':int(j),'label':registry[j]['label'],'group':registry[j]['group'],'tile_coordinate':TILES[t],'input':float(X[j,t]),'V_coefficient':float(C[0,j,t]),'V_term':float(prod[0,j,t]),'A_first_coefficient':float(C[a,j,t]),'A_second_coefficient':float(C[b,j,t]),'gap_term':float(D[j,t])})
        items.sort(key=lambda r:-abs(r['gap_term']))
        records.append({'scene':e['scene'],'index':e['index'],'actions':[ta,tb],'gap':e['gap']['actual'],'visible_tile_terms':bytile,'opponent_river_terms':byriver,'all_nonzero_input_terms':items,'source_state':e['state'],'source_events':e['source_events'],'scope':'All terms retain input-dependent coefficients from the original DAG. No independent or causal attribution. Coordinates in scalar broadcast channels do not identify physical tiles.'})
        if i==0:
            print('S42_VA_DETAIL_FIRST '+json.dumps({'actions':[ta,tb],'gap':e['gap']['actual'],'visible_top':sorted(bytile,key=lambda x:-abs(x['gap_visible_term']))[:8],'candidate_visible':[x for x in bytile if x['tile'] in (ta,tb)],'river':[ {k:v for k,v in r.items() if k!='tile_coordinate_terms'} for r in byriver],'largest_input_terms':items[:12]},allow_nan=False),flush=True)
    result={'source_sha256':SHA,'cases':records,'summary':{'cases':len(records),'raw_targets':47*len(records),'archive_verified':True,'max_error':worst}}
    Path('s42-va-detail-report.json').write_text(json.dumps(result,allow_nan=False))
    print('S42_VA_DETAIL_COMPLETE '+json.dumps(result['summary']),flush=True)
if __name__=='__main__':main(sys.argv[1])
