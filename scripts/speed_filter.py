import json, re

ENR = json.load(open('/data/workspace/cvpr/enriched_all.json'))

# Tokens evidencing the act of acquiring human feedback / preferences / annotations
HF_ACQ = re.compile(
    r'collect(?:ing|ed|ion)?\s+(?:human|preference|annotation)|'
    r'gather(?:ing|ed)?\s+(?:human|preference|annotation)|'
    r'acquir(?:e|ing|ed)\s+(?:human|preference|annotation|feedback)|'
    r'human\s+(?:feedback|preference|annotation|evaluat|label|judg|rating|rater|in[\s\-]the[\s\-]loop)|'
    r'preference\s+(?:data|dataset|datasets|pair|annotation|label|collection)|'
    r'annotat(?:or|ion|ed|ing)|'
    r'user\s+stud(?:y|ies)|crowd[\s\-]?sourc|'
    r'\bRLHF\b|\bDPO\b|reward\s+model',
    re.IGNORECASE)

# Speed / throughput / latency cues
SPEED = re.compile(
    r'\btime[\s\-]*consuming\b|laborious|labor[\s\-]*intensive|painstak|tedious|burden(?:some)?|'
    r'\bslow(?:er|ly)?\b|sluggish|\bfast(?:er|ly)?\b|\brapid(?:ly)?\b|real[\s\-]*time|on[\s\-]*the[\s\-]*fly|'
    r'\b(?:hours?|days?|weeks?|months?)\b(?:\s+of\s+annotat|.+human)|'
    r'latency|throughput|bottleneck|expensive|costly|'
    r'difficult\s+to\s+(?:scale|acquire|obtain|collect)|hard\s+to\s+(?:scale|acquire|obtain|collect)|'
    r'do(?:es)?\s+not\s+scale|impractical|infeasible|prohibitive(?:ly)?|unscalable|'
    r'require(?:s|d)?\s+(?:extensive|substantial|massive|large|significant)\s+(?:human|manual|annotat)|'
    r'reduce[\s\-]*(?:the[\s\-]*)?(?:reliance|dependence|need|cost|burden|effort)|'
    r'without\s+human|eliminate\s+the\s+need|alleviate|avoid\s+(?:the\s+)?(?:human|costly|expensive)',
    re.IGNORECASE)

# Feedback-loop / iterative-training cues
LOOP = re.compile(
    r'feedback\s+loop|in[\s\-]?the[\s\-]?loop|iterativ(?:e|ely)|iteration|'
    r'online\s+(?:RLHF|DPO|preference|reward|fine[\s\-]?tun|learn)|on[\s\-]policy|'
    r'continual|continuous(?:ly)?|repeated(?:ly)?|\bcycle\b|round[\s\-]of[\s\-]?(?:human|feedback|annotat)|'
    r'post[\s\-]?training\s+(?:loop|cycle|feedback)|'
    r'self[\s\-]improv(?:e|ing|ement)|self[\s\-]refin(?:e|ing)|self[\s\-]reward|'
    r'iterativ(?:e|ely)\s+DPO|iterativ(?:e|ely)\s+SFT|iterativ(?:e|ely)\s+reward',
    re.IGNORECASE)

# Proposing alternative TO slow human feedback (AI/synthetic/automated)
ALT = re.compile(
    r'\bAI\s+feedback\b|\bRLAIF\b|synthetic\s+preference|synthetic\s+(?:feedback|annotation|label)|'
    r'automated?\s+(?:judge|evaluat|annotat|reward|preference)|'
    r'(?:LLM|VLM|MLLM|model)\s+as\s+(?:a\s+)?judge|'
    r'(?:VLM|MLLM|LLM)\s+(?:annotator|annotat)|'
    r'verifiable\s+reward|rule[\s\-]based\s+reward|programmatic\s+(?:reward|feedback)|'
    r'replac(?:e|ing|ed)\s+(?:human|manual)|avoid(?:s|ing)?\s+(?:costly|expensive)\s+human',
    re.IGNORECASE)

def find_sentences(text, predicate):
    sents = re.split(r'(?<=[.!?])\s+', text)
    return [s.strip() for s in sents if predicate(s)]

def both_present(s):
    return HF_ACQ.search(s) and (SPEED.search(s) or LOOP.search(s) or ALT.search(s))

rows = []
for p in ENR:
    text = p['title'] + '. ' + p['abstract']
    hf = bool(HF_ACQ.search(text))
    if not hf:
        continue
    speed_hits = SPEED.findall(text)
    loop_hits = LOOP.findall(text)
    alt_hits = ALT.findall(text)
    co_sents = find_sentences(p['abstract'], both_present)
    score = 2 * len(co_sents) + len(set(speed_hits)) + len(set(loop_hits)) + len(set(alt_hits))
    if not (speed_hits or loop_hits or alt_hits):
        continue
    cats = []
    if co_sents and any(SPEED.search(s) for s in co_sents): cats.append('complains-about-speed')
    if co_sents and any(LOOP.search(s) for s in co_sents): cats.append('builds-feedback-loop')
    if co_sents and any(ALT.search(s) for s in co_sents): cats.append('proposes-alternative')
    if not cats:
        if speed_hits and hf: cats.append('mentions-speed-issue')
        if loop_hits and hf: cats.append('mentions-loop')
        if alt_hits and hf: cats.append('mentions-alternative')
    p2 = dict(p)
    p2['_score'] = score
    p2['_speed_hits'] = sorted(set(h.lower() if isinstance(h,str) else h for h in speed_hits))[:6]
    p2['_loop_hits'] = sorted(set(h.lower() if isinstance(h,str) else h for h in loop_hits))[:6]
    p2['_alt_hits'] = sorted(set(h.lower() if isinstance(h,str) else h for h in alt_hits))[:6]
    p2['_co_sents'] = co_sents[:3]
    p2['_categories'] = cats
    rows.append(p2)

rows.sort(key=lambda r: -r['_score'])
print(f'{len(rows)} candidates of 146 (have HF token + ≥1 speed/loop/alt cue)')
print()
for i, r in enumerate(rows[:35], 1):
    cats = ','.join(r['_categories'])
    comp = ', '.join(r['companies'][:2]) if r['companies'] else 'academic'
    print(f"{i:2d}. [{r['_score']:2d}] [{r['day'][-5:]}] [{cats}] {r['title'][:55]}")
    print(f"     ind: {comp}")
    if r['_co_sents']:
        print(f"     >> {r['_co_sents'][0][:180]}")

json.dump(rows, open('/data/workspace/cvpr/speed_candidates.json', 'w'), ensure_ascii=False)
