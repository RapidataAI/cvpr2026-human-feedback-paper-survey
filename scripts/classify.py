import json, re

papers = json.load(open('/data/workspace/cvpr/matched.json'))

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

def sentences(t):
    return re.split(r'(?<=[.!?])\s+', t)

def classify(p):
    title, abs = p['title'], p['abstract']
    text = title + '. ' + abs
    mods = [m for m, rx in MOD_RE.items() if rx.search(text)]
    media = [m for m in mods if m in ('image','video','audio')]
    p['modalities'] = mods
    p['is_media'] = bool(media)
    p['media_modalities'] = media
    # human-feedback limitation: human token + limitation cue in same sentence
    lim_sents = []
    for s in sentences(abs):
        if HUMAN.search(s) and LIMIT.search(s):
            lim_sents.append(s.strip())
    p['hf_limitation'] = bool(lim_sents)
    p['hf_limitation_evidence'] = ' | '.join(lim_sents[:2])
    return p

for p in papers:
    classify(p)

json.dump(papers, open('/data/workspace/cvpr/matched.json','w'), ensure_ascii=False)

high = [p for p in papers if p['has_high_signal']]
high_media = [p for p in high if p['is_media']]
print(f'High-signal papers: {len(high)} | of which image/video/audio: {len(high_media)}')
print(f'High-signal + HF-limitation: {sum(1 for p in high if p["hf_limitation"])}')
print()
print('=== HIGH-SIGNAL PAPERS (sorted: HF-limitation first, then media) ===')
high.sort(key=lambda p: (not p['hf_limitation'], not p['is_media']))
for i, p in enumerate(high, 1):
    flag = 'LIMIT' if p['hf_limitation'] else '     '
    media = ','.join(p['media_modalities']) or '-'
    print(f'{i:2d}. [{flag}] [{media:12s}] {p["title"][:75]}')
    print(f'       terms: {", ".join(p["high_signal_terms"])}')
    if p['hf_limitation']:
        print(f'       >> {p["hf_limitation_evidence"][:160]}')
