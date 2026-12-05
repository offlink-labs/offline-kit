from pathlib import Path
import importlib.util
p=Path(__file__).with_name('structural_context_retrieval.py')
s=importlib.util.spec_from_file_location('candidate',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
def run():
 html='''5. Filesystem access¶\n\nPath.is_pipe()¶\n\nReturn True for a pipe.\n\n5.2. Paths¶\n\nPath.walk()¶\n\nYield directories and filenames.'''
 passages=m.section_passages('x.html',html)
 assert len(passages)==2
 assert passages[0]['section']=='5. Filesystem access¶\nPath.is_pipe()¶'
 assert 'Path.is_pipe()¶\nReturn True for a pipe.' in passages[0]['evidence']
 pdf='''[page 1]\n\nEmergency list\n\nLocal maps\n\n[page 2]\n\nFurther guidance\n\nReview household needs.'''
 pp=m.section_passages('x.pdf',pdf)
 assert pp[0]['section']=='[page 1]'
 assert pp[-1]['section']=='[page 2]'
 book='''Chapter I.]\n\nA single man arrived.\n\nChapter II.]\n\nThe family discussed it.'''
 bp=m.section_passages('x.txt',book)
 assert bp[0]['section']=='Chapter I.]' and bp[1]['section']=='Chapter II.]'
 # Ranking terms can match a source heading while evidence remains verbatim source text.
 ps=[{'id':'heading','path':'a','text':'A file type.', 'section':'Path.is_fifo()¶','rank_text':'Path.is_fifo()¶\nA file type.','evidence':'Path.is_fifo()¶\nA file type.'},
     {'id':'other','path':'b','text':'Unrelated material','section':'','rank_text':'Unrelated material','evidence':'Unrelated material'}]
 ranked=m.lexical_rank(ps,['fifo'])
 assert ranked[0]['id']=='heading' and ranked[0]['evidence']==ps[0]['evidence']
 assert not m.lexical_rank(ps,['missing'])
 print('PASS structural heading/page attachment, verbatim evidence, heading-aware lexical rank and fail-closed empty match')
if __name__=='__main__':run()
