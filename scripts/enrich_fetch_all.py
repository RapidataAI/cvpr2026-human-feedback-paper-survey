import json, re, os, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pypdf import PdfReader

ALLM = json.load(open('/data/workspace/cvpr/matched_all.json'))
PAPERS = [p for p in ALLM if p['has_high_signal']]
OUT = '/data/workspace/cvpr/raw_all.json'

# seed cache from day-1 raw.json + any existing raw_all.json
cache = {}
for fn in ('/data/workspace/cvpr/raw.json', '/data/workspace/cvpr/raw_all.json'):
    if os.path.exists(fn):
        for r in json.load(open(fn)):
            if r.get('page1_text') is not None or r.get('orcids'):
                cache[r['url']] = r

UA = {'User-Agent': 'Mozilla/5.0 (research; poseidon@rapidata.ai)'}

def get(url, timeout=90, binary=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read() if binary else r.read().decode('utf-8', 'replace')

def norm(t): return re.sub(r'[^a-z0-9]', '', t.lower())

def openalex(title):
    try:
        q = urllib.parse.quote(re.sub(r'[^A-Za-z0-9 ]', ' ', title)[:120])
        d = json.loads(get(f'https://api.openalex.org/works?search={q}&per_page=3&mailto=poseidon@rapidata.ai', 30))
        nt = norm(title)
        for w in d['results']:
            wn = norm(w['display_name'] or '')
            if wn[:40] == nt[:40] or nt[:40] in wn or wn[:40] in nt:
                return {au['author']['display_name']: {'orcid': au['author'].get('orcid'),
                        'openalex': au['author'].get('id')} for au in w['authorships']}
    except Exception:
        pass
    return {}

def process(p):
    if p['url'] in cache and cache[p['url']].get('page1_text') is not None:
        c = cache[p['url']]
        # carry forward day
        c['day'] = p.get('day', c.get('day'))
        return c
    rec = {'title': p['title'], 'url': p['url'], 'day': p.get('day')}
    try:
        h = get(p['url'], 60)
        rec['authors'] = [f"{m.split(', ')[1]} {m.split(', ')[0]}" if ', ' in m else m
                          for m in re.findall(r'citation_author" content="([^"]+)"', h)]
        pdf = re.search(r'citation_pdf_url" content="([^"]+)"', h)
        rec['pdf_url'] = pdf.group(1) if pdf else None
        rec['page1_text'] = None
        if rec['pdf_url']:
            raw = get(rec['pdf_url'], 180, binary=True)
            fn = f"/tmp/p_{abs(hash(p['url']))}.pdf"
            open(fn, 'wb').write(raw)
            try: rec['page1_text'] = PdfReader(fn).pages[0].extract_text()
            finally: os.remove(fn)
            rec['pdf_size_mb'] = round(len(raw)/1e6, 1)
        rec['orcids'] = openalex(p['title'])
        rec['fetch_error'] = None
    except Exception as e:
        rec['fetch_error'] = f'{type(e).__name__}: {e}'
    return rec

results = []
errs = 0
cache_hits = 0
with ThreadPoolExecutor(max_workers=6) as ex:
    futs = {ex.submit(process, p): p for p in PAPERS}
    for i, f in enumerate(as_completed(futs), 1):
        r = f.result()
        results.append(r)
        if r.get('fetch_error'): errs += 1
        if i % 10 == 0 or i == len(PAPERS): print(f'{i}/{len(PAPERS)} ({errs} err)', flush=True)
        json.dump(results, open(OUT, 'w'), ensure_ascii=False)
print(f'saved {OUT} | with page1: {sum(1 for r in results if r.get("page1_text"))} / {len(results)}')
