import json, re, os, urllib.request, html as htmllib
from concurrent.futures import ThreadPoolExecutor, as_completed

DAYS = ['2026-06-06', '2026-06-07']
UA = {'User-Agent': 'Mozilla/5.0 research'}

def get(url, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')

ABS_RE = re.compile(r'<div id="abstract"[^>]*>(.*?)</div>', re.DOTALL)
TAG_RE = re.compile(r'<[^>]+>')

def clean(t):
    return re.sub(r'\s+', ' ', htmllib.unescape(TAG_RE.sub('', t))).strip()

def fetch_abstract(p):
    try:
        h = get(p['url'])
        m = ABS_RE.search(h)
        p['abstract'] = clean(m.group(1)) if m else ''
    except Exception as e:
        p['abstract'] = ''; p['error'] = str(e)
    return p

for day in DAYS:
    print(f'=== day {day} ===')
    html_text = get(f'https://openaccess.thecvf.com/CVPR2026?day={day}', 120)
    pat = re.compile(r'<dt class="ptitle">.*?<a href="(/content/CVPR2026/html/[^"]+)">(.*?)</a></dt>', re.DOTALL)
    papers, seen = [], set()
    for m in pat.finditer(html_text):
        url = 'https://openaccess.thecvf.com' + m.group(1)
        if url in seen: continue
        seen.add(url)
        title = clean(m.group(2))
        papers.append({'title': title, 'url': url, 'day': day})
    print(f'  listed: {len(papers)} papers')
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = {ex.submit(fetch_abstract, p): p for p in papers}
        n=0
        for f in as_completed(futs):
            n+=1
            if n % 250 == 0: print(f'  abstracts {n}/{len(papers)}', flush=True)
    miss = sum(1 for p in papers if not p['abstract'])
    print(f'  abstracts done, {miss} missing')
    json.dump(papers, open(f'/data/workspace/cvpr/day_{day}.json', 'w'), ensure_ascii=False)

# combined
combined = []
# day 1 from existing papers_with_abstracts.json
d1 = json.load(open('/data/workspace/cvpr/papers_with_abstracts.json'))
for p in d1: p['day'] = '2026-06-05'
combined.extend(d1)
for day in DAYS:
    combined.extend(json.load(open(f'/data/workspace/cvpr/day_{day}.json')))
json.dump(combined, open('/data/workspace/cvpr/all_papers.json', 'w'), ensure_ascii=False)
print(f'\nTOTAL papers (3 days): {len(combined)}')
