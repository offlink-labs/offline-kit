"""Validate a complete run and build a portable HTML comparison."""
import argparse, json, statistics
from pathlib import Path
from html import escape
from benchmark import MODELS, CASES, score, ROOT, digest
LABELS=['Gemma 3 1B','Qwen 2.5 Coder 3B','Qwen 3 4B','Aya Expanse 8B','Gemma 3 12B']
NAMES=dict(zip(MODELS,LABELS))

def validate_model(model, records):
    rows=[r for r in records if r['model']==model]
    expected={(c[0],i) for c in CASES for i in (1,2)}|{('warm',0),('cold',0)}
    if len(rows)!=len(expected) or {(r['case'],r['repeat']) for r in rows}!=expected:
        raise ValueError('Missing or duplicate response for '+model)
    cases={c[0]:c for c in CASES}
    for r in rows:
        if r['repeat'] and 'error' not in r:
            for k,v in score(cases[r['case']],r['answer']).items():
                if r[k]!=v:
                    raise ValueError('Score mismatch')
    return rows

def summarize(rows,samples):
    cold,warm=[next(r for r in rows if r['case']==key) for key in ('cold','warm')]
    tests=[r for r in rows if r['repeat']]
    def count(prefix,field='passed'):
        return sum(bool(r.get(field)) for r in tests if r['case'][0] in prefix)
    times=[r['ttft_ms'] for r in tests if 'error' not in r]
    baseline=samples[0]['swap_mib']
    return dict(model=rows[0]['model'],strict=count('GRMP'),answers=count('GMP','exact'),
                citations=count('GM','citation'),grounded=count('G'),joint=count('GM'),
                refusals=count('R'),unknown=count('R','exact'),false_refusals=count('GMP','false_refusal'),
                multilingual=count('M'),programming=count('P'),responses=len(times),
                cold_ms=cold['ttft_ms'],median_ms=round(statistics.median(times),1) if times else None,
                warm_tps=warm['tps'],probe_tokens=warm['tokens'],
                peak_pressure=max(x['pressure'] for x in samples),
                start_swap_mib=baseline,peak_growth_mib=round(max(x['swap_mib'] for x in samples)-baseline,2),
                net_swap_mib=round(samples[-1]['swap_mib']-baseline,2))

def report(folder):
    meta=json.loads((folder/'run.json').read_text())
    for file,sha in meta['hashes'].items():
        if digest(ROOT/file)!=sha:
            raise ValueError('Input changed: '+file)
    records=[json.loads(line) for line in (folder/'responses.jsonl').read_text().splitlines()]
    resources=[json.loads(line) for line in (folder/'resources.jsonl').read_text().splitlines()]
    if len(records)!=len(MODELS)*(2*len(CASES)+2) or len(resources)!=len(MODELS):
        raise ValueError('Incomplete run')
    by_model={m:validate_model(m,records) for m in MODELS}
    summary=[summarize(by_model[m],next(r['samples'] for r in resources if r['model']==m)) for m in MODELS]
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    ranked=sorted(summary,key=lambda r:-r['strict'])
    def table(cols,rows):
        return '<div class="scroll"><table><thead><tr>'+''.join('<th>'+escape(k)+'</th>' for k in cols)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+v+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table></div>'
    html="""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Offline Kit | Model comparison</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f6f7f3;color:#172f34;font:16px/1.55 system-ui,sans-serif}
main{max-width:1180px;margin:auto;padding:38px 5% 96px}h1{font-size:clamp(30px,5vw,56px);line-height:1.08;letter-spacing:-.045em;margin:14px 0}h2{margin:38px 0 10px;letter-spacing:-.025em}
p{max-width:85ch;color:#455c5e}small{font-weight:700;letter-spacing:.11em;color:#06685d}.scroll{overflow:auto;background:white;border:1px solid #dbe2de;border-radius:10px}
table{width:100%;white-space:nowrap;font-size:14px;font-variant-numeric:tabular-nums;border-collapse:collapse}
td,th{padding:13px 14px;text-align:right;border-bottom:1px solid #e3e9e5}td:first-child,th:first-child{text-align:left;font-weight:650}
th{color:#f1fffb;background:#173f42;font-size:13px}meter{width:78px;margin-left:9px;vertical-align:middle}
details{background:white;padding:14px;margin:7px 0;border:1px solid #dde4df;border-radius:8px}summary{cursor:pointer;font-weight:600}
details td:not(:first-child){white-space:pre-wrap;min-width:230px;max-width:420px;overflow-wrap:anywhere;text-align:left;vertical-align:top}
.ok{color:#046b59}.miss{color:#a13821}pre{white-space:pre-wrap}select{font:inherit;padding:6px}button{padding:9px 15px;font-weight:600}
</style><main><small>OFFLINE KIT &nbsp; / &nbsp; LOCAL MODEL STUDY</small><h1>Five models on one Mac</h1>"""
    html+=f"<p>{escape(meta['chip'])} · {meta['ram_gib']} GiB · macOS {meta['macos']} · Ollama {meta['ollama']} · {meta['started'][:10]} UTC</p>"
    top=ranked[0]
    best=max(ranked,key=lambda row:row['joint'])
    html+=f"""<h2>What stands out</h2>
    <p><b>{NAMES[top['model']]}</b> earned {top['strict']}/40 full-credit responses.
    <b>{NAMES[best['model']]}</b> scored {best['joint']}/24 on questions requiring both an answer and citations.
    It responded UNKNOWN {best['unknown']}/8 times when the evidence was insufficient and
    followed the no-citation rule on {best['refusals']}/8.</p>"""
    if not any(r.get('exact') for r in records if r['case']=='G4'):
        html+='<p><b>Shared failure.</b> All five missed G4 in both orders. The laboratory had 32 jars and shipped 13, leaving 19. Check computed quantities separately even when the model cites the right notes.</p>'
    html+='<h2>Answer quality</h2><p>20 synthetic questions, asked twice. The second pass reversed the notes. Full credit requires the exact answer and all required citations, with no extra sources. The two passes share questions and are not independent samples.</p>'
    html+=table(['Model','Full credit /40','Facts /16','Refusals /8','Languages /8','Code /8'],
        [[NAMES[r['model']],f"<b>{r['strict']}</b><meter min='0' max='40' value='{r['strict']}'></meter>"]+[str(r[k]) for k in ['grounded','refusals','multilingual','programming']] for r in ranked])
    html+='<h2>Where answers went wrong</h2><p>Answer match ignores bracketed references. Citation match checks the complete set of note IDs, even when the answer is wrong. Joint credit requires both on the 24 source-based trials. False refusals count explicit UNKNOWN responses on answerable trials.</p>'
    html+=table(['Model','Answer match /32','Citation match /24','Joint /24','False refusals','UNKNOWN /8'],
        [[NAMES[r['model']]]+[str(r[k]) for k in ['answers','citations','joint','false_refusals','unknown']] for r in ranked])
    html+='<h2>Offline performance</h2><p>First visible token after unload versus median first token across warm tasks. Speed uses a separate warm counting prompt with up to 64 generated tokens. One model was loaded at a time. File caches were not cleared. Swap and pressure are system-wide samples taken about twice a second.</p>'
    html+=table(['Model','Replies /40','Cold ms','Warm ms','Tokens/s','Peak pressure','Peak swap Δ MiB'],
        [[NAMES[r['model']]]+[str(r[k]) for k in ['responses','cold_ms','median_ms','warm_tps','peak_pressure','peak_growth_mib']] for r in ranked])
    html+='<p>Pressure codes are raw macOS readings. 1 is normal, 2 warning and 4 critical. Host activity and test order can affect results. This measures locally served models with supplied notes. It does not measure application retrieval, programming execution, or safety on an 8 GB Mac.</p>'
    html+='<h2>Inspect the responses</h2><label>Show <select onchange="for(const d of document.querySelectorAll(\'details\')) d.hidden=this.value && this.value!==d.dataset.kind"><option value="">All questions</option>'+''.join(f'<option>{x}</option>' for x in ['grounding','refusal','multilingual','programming'])+'</select></label>'
    for cid,kind,q,gold,refs,sources in CASES:
        html+=f'<details data-kind="{kind}"><summary>{cid} &nbsp; {escape(q.splitlines()[0])}</summary>'
        if '\n' in q:html+='<pre>'+escape(q)+'</pre>'
        html+=''.join(f'<p>[{k}] {escape(v)}</p>' for k,v in sources.items())+f'<p><b>Expected</b> &nbsp;{escape(gold)} '+''.join(f' [{k}]' for k in refs)+'</p>'
        answers=[]
        for model,rows in by_model.items():
            cols=[NAMES[model]]
            for r in sorted((v for v in rows if v['case']==cid),key=lambda v:v['repeat']):
                flag='<b class="ok">Pass</b>' if r.get('passed') else '<b class="miss">Miss</b>'
                cols.append(flag+' · '+escape(r.get('answer',r.get('error'))))
            answers.append(cols)
        html+=table(['Model','Original order','Second pass'],answers)+'</details>'
    (folder/'comparison.html').write_text(html+'</main></html>\n')
    return ranked

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    print(json.dumps(report(parser.parse_args().folder),indent=2))
