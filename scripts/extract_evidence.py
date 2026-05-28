import json, re

FULL = {r['url']: r for r in json.load(open('/data/workspace/cvpr/fulltext.json'))}
CANDS = json.load(open('/data/workspace/cvpr/speed_candidates.json'))[:32]

HF_ACQ = re.compile(
    r'collect(?:ing|ed|ion)?\s+(?:human|preference|annotation)|'
    r'gather(?:ing|ed)?\s+(?:human|preference|annotation)|'
    r'acquir(?:e|ing|ed)\s+(?:human|preference|annotation|feedback)|'
    r'human\s+(?:feedback|preference|annotation|evaluat|label|judg|rating|rater|in[\s\-]the[\s\-]loop)|'
    r'preference\s+(?:data|dataset|datasets|pair|annotation|label|collection)|'
    r'\bannotat(?:or|ors|ion|ed|ing)\b|'
    r'user\s+stud(?:y|ies)|crowd[\s\-]?sourc|'
    r'\bRLHF\b|\bDPO\b|reward\s+model|reward\s+signal',
    re.IGNORECASE)

SPEED = re.compile(
    r'\btime[\s\-]*consuming\b|laborious|labor[\s\-]*intensive|painstak|tedious|burden(?:some)?|'
    r'\bslow(?:er|ly)?\b|sluggish|\bfast(?:er|ly)?\b|\brapid(?:ly)?\b|real[\s\-]*time|on[\s\-]*the[\s\-]*fly|'
    r'\b(?:hours?|days?|weeks?|months?)\b|latency|throughput|bottleneck|expensive|costly|'
    r'difficult\s+to\s+(?:scale|acquire|obtain|collect)|hard\s+to\s+(?:scale|acquire|obtain|collect)|'
    r'do(?:es)?\s+not\s+scale|impractical|infeasible|prohibitive(?:ly)?|unscalable|'
    r'require(?:s|d)?\s+(?:extensive|substantial|massive|large|significant)\s+(?:human|manual|annotat)|'
    r'reduce[\s\-]*(?:the[\s\-]*)?(?:reliance|dependence|need|cost|burden|effort)|'
    r'without\s+human|eliminate\s+the\s+need|alleviate|avoid\s+(?:the\s+)?(?:human|costly|expensive)|'
    r'scarcity|\bscarce\b|scalab',
    re.IGNORECASE)

LOOP = re.compile(
    r'feedback\s+loop|in[\s\-]?the[\s\-]?loop|iterativ(?:e|ely)|\bonline\b|on[\s\-]policy|'
    r'continual|repeated(?:ly)?|round[\s\-]of[\s\-]?(?:human|feedback|annotat)|'
    r'post[\s\-]?training|self[\s\-]improv|self[\s\-]refin|self[\s\-]reward|'
    r'co[\s\-]evolv|co[\s\-]evolut|active\s+learning',
    re.IGNORECASE)

ALT = re.compile(
    r'\bAI\s+feedback\b|\bRLAIF\b|synthetic\s+preference|synthetic\s+(?:feedback|annotation|label)|'
    r'automated?\s+(?:judge|evaluat|annotat|reward|preference)|'
    r'(?:LLM|VLM|MLLM|model)\s+as\s+(?:a\s+)?judge|'
    r'(?:VLM|MLLM|LLM)\s+(?:annotator|annotat)|'
    r'verifiable\s+reward|rule[\s\-]based\s+reward|programmatic\s+(?:reward|feedback)|'
    r'replac(?:e|ing|ed)\s+(?:human|manual)|avoid(?:s|ing)?\s+(?:costly|expensive)\s+human',
    re.IGNORECASE)

def split_sents(text):
    # PDF text has noisy line breaks; collapse first then split
    text = re.sub(r'-\n', '', text)   # join hyphenated line breaks
    text = re.sub(r'\s+', ' ', text)
    return re.split(r'(?<=[.!?])\s+(?=[A-Z(])', text)

def find_evidence(text, max_n=6):
    sents = split_sents(text)
    out = []
    for s in sents:
        if len(s) < 40 or len(s) > 600: continue
        s_low = s.lower()
        has_hf = HF_ACQ.search(s) is not None
        sp = SPEED.search(s) is not None
        lp = LOOP.search(s) is not None
        al = ALT.search(s) is not None
        if has_hf and (sp or lp or al):
            tags = []
            if sp: tags.append('SPEED')
            if lp: tags.append('LOOP')
            if al: tags.append('ALT')
            out.append((s.strip(), tags))
        if len(out) >= max_n:
            break
    return out

# A TIGHTER acquisition-specific token (excludes generic "reward signal/model")
HF_TIGHT = re.compile(
    r'human\s+(?:feedback|preference|annotation|evaluat|label|judg|rating|rater|expert|study|in[\s\-]the[\s\-]loop)|'
    r'preference\s+(?:data|dataset|datasets|pair|annotation|label|collection)|'
    r'collect(?:ing|ed|ion)?\s+(?:human|preference|annotation|feedback)|'
    r'gather(?:ing|ed)?\s+(?:human|preference|annotation|feedback)|'
    r'acquir(?:e|ing|ed)\s+(?:human|preference|annotation|feedback)|'
    r'\bannotat(?:or|ors|ion|ions|ed|ing)\b|'
    r'manual(?:ly)?\s+(?:annotat|label|rank|score)|'
    r'user\s+stud(?:y|ies)|crowd[\s\-]?sourc',
    re.IGNORECASE)

def has_primary_signal(s, tags):
    # primary signal = the speed/loop cue applies SPECIFICALLY to HF acquisition,
    # i.e., the sentence also contains a tight human/annotation token
    return ('SPEED' in tags or 'LOOP' in tags or 'ALT' in tags) and HF_TIGHT.search(s)

def categorize(evidence):
    cats = set()
    primary = 0
    for s, tags in evidence:
        is_primary = has_primary_signal(s, tags)
        if is_primary: primary += 1
        if 'SPEED' in tags and is_primary: cats.add('complains-about-speed/cost')
        if 'LOOP' in tags and is_primary: cats.add('builds-feedback-loop')
        if 'ALT' in tags and is_primary: cats.add('proposes-alternative-to-HF')
    return sorted(cats), primary

results = []
for cand in CANDS:
    ft = FULL.get(cand['url'], {}).get('full_text') or ''
    abstract = cand['abstract']
    ev_ft = find_evidence(ft, max_n=8)
    ev_abs = find_evidence(abstract, max_n=3)
    # de-dupe sentences appearing in both abstract and full text
    abs_set = {s for s, _ in ev_abs}
    ev_ft_unique = [(s, t) for s, t in ev_ft if s not in abs_set]
    # final evidence set: abstract first, then full-text unique
    evidence = ev_abs + ev_ft_unique
    if not evidence:
        continue
    cats, primary = categorize(evidence)
    if primary == 0:
        # no sentence ties speed/loop/alt to a tight HF-acquisition token → skip
        continue
    # final score: primary-signal sentences dominate
    score = 3 * primary + sum(1 for s, t in evidence if not has_primary_signal(s, t))
    results.append({
        'title': cand['title'], 'url': cand['url'], 'day': cand['day'],
        'pdf_url': cand.get('pdf_url'), 'authors': cand.get('authors', []),
        'companies': cand.get('companies', []), 'institutions': cand.get('institutions', []),
        'is_industry': bool(cand.get('companies')),
        'matched_terms': cand.get('matched_terms', []),
        'high_signal_terms': cand.get('high_signal_terms', []),
        'is_media': cand.get('is_media', False),
        'hf_limitation': cand.get('hf_limitation', False),
        'abstract': abstract,
        'categories': cats,
        'evidence': evidence[:6],
        'primary_count': primary,
        'score': score,
    })

results.sort(key=lambda r: (-r['score'], not r['is_industry']))
json.dump(results, open('/data/workspace/cvpr/feedback_loop_papers.json', 'w'), ensure_ascii=False)

print(f'PAPERS WITH EVIDENCE: {len(results)}')
print()
for i, r in enumerate(results, 1):
    cats = ' | '.join(r['categories'])
    ind = ', '.join(r['companies'][:2]) if r['companies'] else 'academic'
    print(f"{'★' if r['is_industry'] else ' '} {i:2d}. [{r['score']:2d}] [{r['day'][-5:]}] [{ind}]")
    print(f"      {r['title'][:80]}")
    print(f"      categories: {cats}")
    print(f"      >> {r['evidence'][0][0][:200]}")
    if len(r['evidence']) > 1:
        print(f"      >> {r['evidence'][1][0][:200]}")
    print()
