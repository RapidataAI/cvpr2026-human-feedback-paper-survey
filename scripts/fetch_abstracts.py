import json, re, os, sys, time, html as htmllib
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.request

papers = json.load(open('/data/workspace/cvpr/papers.json'))
OUT = '/data/workspace/cvpr/papers_with_abstracts.json'

# resume support
done = {}
if os.path.exists(OUT):
    for r in json.load(open(OUT)):
        if r.get('abstract'):
            done[r['url']] = r

ABS_RE = re.compile(r'<div id="abstract"[^>]*>(.*?)</div>', re.DOTALL)
TAG_RE = re.compile(r'<[^>]+>')

def clean(t):
    t = TAG_RE.sub('', t)
    t = htmllib.unescape(t)
    return re.sub(r'\s+', ' ', t).strip()

def fetch(p):
    if p['url'] in done:
        return done[p['url']]
    for attempt in range(3):
        try:
            req = urllib.request.Request(p['url'], headers={'User-Agent': 'Mozilla/5.0 research'})
            with urllib.request.urlopen(req, timeout=30) as r:
                h = r.read().decode('utf-8', 'replace')
            m = ABS_RE.search(h)
            return {'title': p['title'], 'url': p['url'], 'abstract': clean(m.group(1)) if m else ''}
        except Exception as e:
            if attempt == 2:
                return {'title': p['title'], 'url': p['url'], 'abstract': '', 'error': str(e)}
            time.sleep(1 + attempt)

results = []
errs = 0
with ThreadPoolExecutor(max_workers=12) as ex:
    futs = {ex.submit(fetch, p): p for p in papers}
    for i, f in enumerate(as_completed(futs), 1):
        r = f.result()
        results.append(r)
        if not r.get('abstract'):
            errs += 1
        if i % 200 == 0:
            print(f'{i}/{len(papers)} fetched, {errs} missing abstracts', flush=True)

json.dump(results, open(OUT, 'w'), ensure_ascii=False)
got = sum(1 for r in results if r.get('abstract'))
print(f'DONE: {len(results)} pages, {got} with abstracts, {len(results)-got} missing')
