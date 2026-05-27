import json, re

papers = json.load(open('/data/workspace/cvpr/papers_with_abstracts.json'))

# term -> regex. Multiword allows flexible whitespace/hyphen. Optional trailing plural.
def phrase(*words):
    return r'\b' + r'[\s\-]+'.join(words) + r's?\b'

TERMS = {
    'RLHF': r'\bRLHF\b',
    'DPO': r'\bDPO\b',
    'preference optimization': phrase('preference', 'optimization'),
    'human preference': phrase('human', 'preference'),
    'preference learning': phrase('preference', 'learning'),
    'human feedback': phrase('human', 'feedback'),
    'reward model': r'\breward[\s\-]+model(?:s|ing|led|ed)?\b',
    'reward modeling': r'\breward[\s\-]+model(?:ing|led)\b',
    'alignment': r'\balignment\b',
    'AI feedback': r'\bAI[\s\-]+feedback\b|\bRLAIF\b',
    'human evaluation': r'\bhuman[\s\-]+evaluation\b|\bhuman[\s\-]+eval\b',
    'pairwise comparison': phrase('pairwise', 'comparison') + r'|\bpair[\s\-]?wise[\s\-]+comparison',
    'ranking loss': phrase('ranking', 'loss'),
    'direct preference': phrase('direct', 'preference'),
    'annotator': r'\bannotator(?:s)?\b',
    'evaluation benchmark': phrase('evaluation', 'benchmark'),
    'human perception': phrase('human', 'perception'),
    'subjective evaluation': r'\bsubjective[\s\-]+(?:evaluation|assessment|quality|test|study|score)',
    'VLM judge': r'\b(?:VLM|MLLM|LLM|LVLM)[\s\-]+(?:as[\s\-]+)?(?:a[\s\-]+)?judge',
    'automated judge': r'\b(?:automat(?:ed|ic)|auto)[\s\-]+judge|\bmodel[\s\-]+as[\s\-]+(?:a[\s\-]+)?judge\b',
    'reward hacking': phrase('reward', 'hacking'),
    'synthetic preference': phrase('synthetic', 'preference'),
    'preference dataset': phrase('preference', 'data') + r'|' + phrase('preference', 'dataset'),
}
TERM_RE = {k: re.compile(v, re.IGNORECASE) for k, v in TERMS.items()}

# High-signal preference/RL terms vs broad/noisy terms
HIGH = {'RLHF','DPO','preference optimization','human preference','preference learning',
        'human feedback','reward model','reward modeling','AI feedback','direct preference',
        'reward hacking','synthetic preference','preference dataset','ranking loss',
        'pairwise comparison','VLM judge','automated judge'}
BROAD = {'alignment','annotator','human evaluation','evaluation benchmark',
         'human perception','subjective evaluation'}

from collections import Counter
term_counts = Counter()
per_signal = Counter()
matched_papers = []

for p in papers:
    text = p['title'] + '  ||  ' + p['abstract']
    hits = []
    for term, rx in TERM_RE.items():
        if rx.search(text):
            hits.append(term)
    if not hits:
        continue
    for h in hits:
        term_counts[h] += 1
    high_hits = [h for h in hits if h in HIGH]
    p2 = dict(p)
    p2['matched_terms'] = hits
    p2['high_signal_terms'] = high_hits
    p2['has_high_signal'] = bool(high_hits)
    matched_papers.append(p2)
    per_signal['high' if high_hits else 'broad_only'] += 1

print('Total papers:', len(papers))
print('Papers matching >=1 term:', len(matched_papers))
print('  with >=1 HIGH-signal term:', per_signal['high'])
print('  matching only BROAD terms:', per_signal['broad_only'])
print()
print('=== Per-term hit counts (across all matched papers) ===')
for t in TERMS:
    print(f'  {term_counts[t]:4d}  {t}')

json.dump(matched_papers, open('/data/workspace/cvpr/matched.json','w'), ensure_ascii=False)
