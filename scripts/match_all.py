import json, re
from collections import Counter

papers = json.load(open('/data/workspace/cvpr/all_papers.json'))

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
HIGH = {'RLHF','DPO','preference optimization','human preference','preference learning',
        'human feedback','reward model','reward modeling','AI feedback','direct preference',
        'reward hacking','synthetic preference','preference dataset','ranking loss',
        'pairwise comparison','VLM judge','automated judge'}

MOD = {
    'audio': r'\b(audio|speech|sound|music|voice|acoustic|TTS|text-to-speech|song|singing|waveform|lyric|vocal|phoneme)\b',
    'video': r'\b(video|videos|temporal|motion|frame-level|T2V|text-to-video|video-to-|animation|animate|talking[\s\-]head|dynamic scene|spatio-temporal)\b',
    'image': r'\b(image|images|T2I|text-to-image|photo|portrait|painting|aesthetic|visual quality|image generation|image editing|super-resolution|inpainting|figure|picture|diffusion)\b',
    '3d': r'\b(3D|point cloud|point clouds|mesh|NeRF|gaussian splat|voxel|SDF|shape|reconstruction|depth)\b',
    'text_llm': r'\b(large language model|\bLLM\b|language model|chatbot|text generation|document)\b',
}
MOD_RE = {k: re.compile(v, re.IGNORECASE) for k, v in MOD.items()}
HUMAN = re.compile(r'human[\s\-]*(feedback|preference|prefer|annotat|evaluat|label|judg|rating|rater|assess|perception|study|expert)|'
                   r'\bannotat(or|ion|ors|ions|ed|ing)\b|manual(ly)?[\s\-]*(annotat|label)|hand[\s\-]*(annotat|label|craft)|'
                   r'preference (data|dataset|datasets|label|annotation|pair)|human[\s\-]*in[\s\-]*the[\s\-]*loop|'
                   r'collect(ing|ed)? (human|preference|annotation)|user study|user studies|crowd[\s\-]*sourc|subjective', re.IGNORECASE)
LIMIT = re.compile(r'\b(expensive|costly|\bcost(s|ly)?\b|time[\s\-]*consuming|laborious|labor[\s\-]*intensive|labour|tedious|'
                   r'scarce|scarcity|limited|scal(e|able|ability|ing)|unscalable|noisy|noise|inconsistent|subjectiv|'
                   r'\bbias(ed|es)?\b|unreliable|burden|intensive|bottleneck|prohibitive|impractical|infeasible|'
                   r'insufficient|lack(s|ing)?|reduce[\s\-]*(the[\s\-]*)?(reliance|dependence|need)|reliance on|'
                   r'without[\s\-]*human|eliminate[\s\-]*the[\s\-]*need|alleviate|avoid[\s\-]*(the[\s\-]*)?(need|human|costly)|'
                   r'hinder|hamper|resource[\s\-]*intensive|painstaking|hard to (obtain|collect|scale|acquire)|'
                   r'difficult to (obtain|collect|scale|acquire)|challenging to (obtain|collect|scale)|'
                   r'do(es)? not (scale|generalize)|require(s|d)? (extensive|substantial|significant|massive|large)[\s\-]*(human|manual|amount))', re.IGNORECASE)

term_counts = Counter()
per_signal = Counter()
matched = []
for p in papers:
    text = p['title'] + '  ||  ' + p['abstract']
    hits = [t for t, rx in TERM_RE.items() if rx.search(text)]
    if not hits: continue
    for h in hits: term_counts[h] += 1
    high_hits = [h for h in hits if h in HIGH]
    p2 = dict(p)
    p2['matched_terms'] = hits
    p2['high_signal_terms'] = high_hits
    p2['has_high_signal'] = bool(high_hits)
    # modality
    full = p['title'] + '. ' + p['abstract']
    mods = [m for m, rx in MOD_RE.items() if rx.search(full)]
    media = [m for m in mods if m in ('image', 'video', 'audio')]
    p2['modalities'] = mods
    p2['is_media'] = bool(media)
    p2['media_modalities'] = media
    # hf limitation
    sents = re.split(r'(?<=[.!?])\s+', p['abstract'])
    lim_s = [s.strip() for s in sents if HUMAN.search(s) and LIMIT.search(s)]
    p2['hf_limitation'] = bool(lim_s)
    p2['hf_limitation_evidence'] = ' | '.join(lim_s[:2])
    per_signal['high' if high_hits else 'broad_only'] += 1
    matched.append(p2)

print('TOTAL papers (3 days):', len(papers))
print('match ≥1 term:', len(matched))
print('  high-signal:', per_signal['high'])
print('     of which image/video/audio:', sum(1 for p in matched if p['has_high_signal'] and p['is_media']))
print('     of which HF-limitation:', sum(1 for p in matched if p['has_high_signal'] and p['is_media'] and p['hf_limitation']))
print('  broad-only:', per_signal['broad_only'])
print('\n=== per-term hits ===')
for t in TERMS: print(f'  {term_counts[t]:5d}  {t}')

print('\n=== papers per day ===')
day_counts = Counter(p['day'] for p in papers)
matched_per_day = Counter(p['day'] for p in matched)
high_per_day = Counter(p['day'] for p in matched if p['has_high_signal'])
for d in sorted(day_counts):
    print(f'  {d}: {day_counts[d]} total, {matched_per_day[d]} matched, {high_per_day[d]} high-signal')

json.dump(matched, open('/data/workspace/cvpr/matched_all.json', 'w'), ensure_ascii=False)
