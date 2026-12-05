import importlib.util
from pathlib import Path
p=Path(__file__).with_name('independent_source_recall.py')
spec=importlib.util.spec_from_file_location('candidate',p)
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

def run():
    items=[
      {'id':'decoy','path':'decoy','text':'orbital history'} ,
      {'id':'target','path':'target','text':'The blue lantern provides amber light'},
      {'id':'common','path':'common','text':'blue light examples'},
    ]
    vectors=[[1.0,0.0],[0.0,1.0],[0.7,0.3]]
    # Semantic prefers decoy; independent lexical source recall still admits target.
    result=mod.hybrid_retrieve(items,[1.0,0.0],['lantern','amber'],vectors,
        {'lantern':{'lantern'},'amber':{'amber'}},source_limit=2,passage_limit=5,context_limit=2)
    assert 'target' in result['sources']
    assert any(x['id']=='target' for x in result['context'])
    assert not mod.lexical_passage_scores(items,['no-such-term'])
    assert mod.normalize('  THE\n  Blue  ')== 'the blue'
    assert len(mod.rrf([items[0]],[items[1]]))==2
    try: mod.hybrid_retrieve(items,[1.0],[ ],vectors)
    except ValueError: pass
    else: raise AssertionError('vector mismatch must fail closed')
    print('PASS synthetic independent-source recall, bounded fusion, normalization, vector-count guard')

if __name__=='__main__':run()
