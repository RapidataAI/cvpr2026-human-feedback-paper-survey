import json, os, urllib.request, re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pypdf import PdfReader

CANDS = json.load(open('/data/workspace/cvpr/speed_candidates.json'))[:32]  # top 32
OUT = '/data/workspace/cvpr/fulltext.json'
done = {}
if os.path.exists(OUT):
    for r in json.load(open(OUT)):
        if r.get('full_text'):
            done[r['url']] = r

UA = {'User-Agent': 'Mozilla/5.0 research'}

def get(url, timeout=180, binary=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read() if binary else r.read().decode('utf-8','replace')

def process(p):
    if p['url'] in done: return done[p['url']]
    rec = {'title': p['title'], 'url': p['url'], 'day': p['day'],
           'pdf_url': p.get('pdf_url'), 'full_text': None, 'pages': 0, 'pdf_mb': 0}
    try:
        if not rec['pdf_url']:  # re-derive
            h = get(p['url'], 60)
            m = re.search(r'citation_pdf_url" content="([^"]+)"', h)
            rec['pdf_url'] = m.group(1) if m else None
        raw = get(rec['pdf_url'], 240, binary=True)
        fn = f"/tmp/full_{abs(hash(p['url']))}.pdf"
        open(fn, 'wb').write(raw)
        try:
            r = PdfReader(fn)
            rec['pages'] = len(r.pages)
            parts = []
            for pg in r.pages:
                try: parts.append(pg.extract_text() or '')
                except Exception: pass
            rec['full_text'] = '\n'.join(parts)
            rec['pdf_mb'] = round(len(raw)/1e6, 1)
        finally:
            os.remove(fn)
    except Exception as e:
        rec['err'] = f'{type(e).__name__}: {e}'
    return rec

results = []
errs = 0
with ThreadPoolExecutor(max_workers=4) as ex:
    futs = {ex.submit(process, p): p for p in CANDS}
    for i, f in enumerate(as_completed(futs), 1):
        r = f.result()
        results.append(r)
        if r.get('err'): errs += 1
        if i % 5 == 0 or i == len(CANDS): print(f'{i}/{len(CANDS)} ({errs} err)', flush=True)
        json.dump(results, open(OUT, 'w'), ensure_ascii=False)

print(f'done. pages: {sum(r["pages"] for r in results)} | total {sum(r["pdf_mb"] for r in results):.1f}MB')
