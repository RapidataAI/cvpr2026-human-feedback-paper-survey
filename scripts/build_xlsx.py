import json, re
from collections import Counter
from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

papers = json.load(open('/data/workspace/cvpr/matched.json'))

ALL_TERMS = ['RLHF','DPO','preference optimization','human preference','preference learning',
    'human feedback','reward model','reward modeling','alignment','AI feedback','human evaluation',
    'pairwise comparison','ranking loss','direct preference','annotator','evaluation benchmark',
    'human perception','subjective evaluation','VLM judge','automated judge','reward hacking',
    'synthetic preference','preference dataset']
HIGH = {'RLHF','DPO','preference optimization','human preference','preference learning',
    'human feedback','reward model','reward modeling','AI feedback','direct preference',
    'reward hacking','synthetic preference','preference dataset','ranking loss',
    'pairwise comparison','VLM judge','automated judge'}
BROAD_RELEVANT = {'human evaluation','human perception','subjective evaluation',
    'evaluation benchmark','annotator'}  # broad but topically relevant (excludes 'alignment')

term_counts = Counter()
for p in papers:
    for t in p['matched_terms']:
        term_counts[t] += 1

# Partitions
high = [p for p in papers if p['has_high_signal']]
broad_only = [p for p in papers if not p['has_high_signal']]
# broad relevance hint
for p in broad_only:
    non_align = [t for t in p['matched_terms'] if t != 'alignment']
    p['_relevance'] = 'human-eval/perception/etc.' if any(t in BROAD_RELEVANT for t in non_align) else 'alignment-only'

priority = [p for p in high if p['is_media'] and p['hf_limitation']]

def sortkey(p):
    return (not p['hf_limitation'], not p['is_media'], -len(p['high_signal_terms']), -len(p['matched_terms']))
high.sort(key=sortkey)
priority.sort(key=lambda p: (-len(p['high_signal_terms']), -len(p['matched_terms'])))
broad_only.sort(key=lambda p: (p['_relevance']!='human-eval/perception/etc.', not p['is_media'], not p['hf_limitation']))

# ---------- styling ----------
HDR_FILL = PatternFill('solid', fgColor='1F4E78')
HDR_FONT = Font(bold=True, color='FFFFFF', size=11)
PRI_FILL = PatternFill('solid', fgColor='FCE4D6')
TITLE_FONT = Font(bold=True, size=16, color='1F4E78')
H2_FONT = Font(bold=True, size=12, color='1F4E78')
WRAP = Alignment(wrap_text=True, vertical='top')
TOP = Alignment(vertical='top')
CTR = Alignment(horizontal='center', vertical='top')
thin = Side(style='thin', color='D9D9D9')
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
LINK = Font(color='0563C1', underline='single')

COLS = [
    ('#', 5, 'center'),
    ('Title', 52, 'wrap'),
    ('Media modality', 14, 'center'),
    ('All modalities', 16, 'wrap'),
    ('Matched terms', 30, 'wrap'),
    ('High-signal terms', 28, 'wrap'),
    ('# terms', 8, 'center'),
    ('High-signal?', 11, 'center'),
    ('HF-limitation?', 13, 'center'),
    ('HF-limitation evidence (from abstract)', 60, 'wrap'),
    ('Abstract', 90, 'wrap'),
    ('URL', 22, 'wrap'),
]

def add_data_sheet(wb, name, rows, show_relevance=False):
    ws = wb.create_sheet(name)
    cols = list(COLS)
    if show_relevance:
        cols = cols[:6] + [('Relevance', 22, 'center')] + cols[6:]
    # header
    for c,(h,w,_) in enumerate(cols,1):
        cell = ws.cell(1,c,h); cell.fill=HDR_FILL; cell.font=HDR_FONT
        cell.alignment=Alignment(wrap_text=True,vertical='center',horizontal='center'); cell.border=BORDER
        ws.column_dimensions[get_column_letter(c)].width=w
    ws.freeze_panes='A2'; ws.row_dimensions[1].height=30
    for i,p in enumerate(rows,1):
        vals = [i, p['title'], ', '.join(p['media_modalities']) or '—',
                ', '.join(p['modalities']) or '—', ', '.join(p['matched_terms']),
                ', '.join(p['high_signal_terms']) or '—', len(p['matched_terms']),
                'Yes' if p['has_high_signal'] else 'No',
                'Yes' if p['hf_limitation'] else 'No',
                p['hf_limitation_evidence'], p['abstract'], p['url']]
        if show_relevance:
            vals = vals[:6] + [p.get('_relevance','')] + vals[6:]
        r=i+1
        for c,v in enumerate(vals,1):
            cell=ws.cell(r,c,v); cell.border=BORDER
            _,_,al = cols[c-1]
            cell.alignment = WRAP if al=='wrap' else (CTR if al=='center' else TOP)
        # URL hyperlink (last col)
        ucell=ws.cell(r,len(cols)); ucell.hyperlink=p['url']; ucell.value='link'; ucell.font=LINK; ucell.alignment=CTR
        # highlight HF-limitation rows
        if p['hf_limitation']:
            for c in range(1,len(cols)+1):
                ws.cell(r,c).fill=PRI_FILL
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(rows)+1}"
    return ws

wb = Workbook()

# ---------- README ----------
ws = wb.active; ws.title='README'
ws.column_dimensions['A'].width=30; ws.column_dimensions['B'].width=95
r=1
def line(label, val='', font=None, fill=None):
    global r
    a=ws.cell(r,1,label); b=ws.cell(r,2,val)
    if font: a.font=font
    a.alignment=TOP; b.alignment=WRAP
    if fill: a.fill=fill; b.fill=fill
    r+=1
ws.cell(1,1,'CVPR 2026 — Preference / Human-Feedback Papers (image · video · audio)').font=TITLE_FONT
r=3
line('Source', 'https://openaccess.thecvf.com/CVPR2026?day=2026-06-05')
line('Generated', str(date.today()))
line('Scope', 'Papers listed for conference day 2026-06-05 only (1,323 papers on that page).')
line('Matching basis', 'Title + abstract text (fetched per-paper). NOT full PDF body — see caveats.')
r+=1
line('HOW TO READ THIS WORKBOOK', '', H2_FONT)
line('1. Priority - HF limitations', 'Image/video/audio papers with a high-signal preference term AND explicit human-feedback limitations. THIS IS YOUR "FOCUS FIRST" SET.')
line('2. Core - preference & reward', 'All papers matching a high-signal term (RLHF/DPO/preference/reward/etc.). Peach rows = HF-limitation. is_media column flags image/video/audio.')
line('3. Broad matches', 'Papers matching ONLY broad terms (mostly "alignment"). Lower relevance; kept for completeness. Use the Relevance column to filter out "alignment-only".')
r+=1
line('COUNTS', '', H2_FONT)
line('Total papers on page', str(len(papers) and 1323))
line('Match ≥1 listed term', str(len(papers)))
line('  → high-signal (preference/reward/RLHF/judge)', str(len(high)))
line('     → of those, image/video/audio', str(sum(1 for p in high if p['is_media'])))
line('     → of those, w/ HF-limitation (Priority sheet)', str(len(priority)))
line('  → broad-only (alignment / human-eval / perception)', str(len(broad_only)))
r+=1
line('TERMS & HIT COUNTS (■ = high-signal)', '', H2_FONT)
for t in ALL_TERMS:
    line(('■ ' if t in HIGH else '   ')+t, str(term_counts[t]))
r+=1
line('CAVEATS', '', H2_FONT)
line('• "alignment" is noisy', '243 hits, but in CVPR this is overwhelmingly geometric / cross-modal / feature alignment, NOT RLHF-style preference alignment. Isolated into the Broad sheet.')
line('• Title+abstract only', 'The CVF listing exposes title+abstract; full PDF bodies were not parsed. A paper could use a term only in its body and be missed. Terms 0-count here (AI feedback, ranking loss, automated judge, synthetic preference) had no title/abstract hit.')
line('• HF-limitation is heuristic', 'Flagged when a human/annotation/preference token co-occurs with a limitation cue (expensive, scarce, noisy, subjective, time-consuming, hard-to-scale, …) in the same sentence. Always verify via the evidence column.')
line('• Modality is auto-classified', 'From keyword cues; some 3D/VLM/LLM papers surface because they also involve images. The "All modalities" column shows the full picture.')
line('• Single day', 'Only day=2026-06-05. Other CVPR days have separate listings not included here.')

add_data_sheet(wb, 'Priority - HF limitations', priority)
add_data_sheet(wb, 'Core - preference & reward', high)
add_data_sheet(wb, 'Broad matches', broad_only, show_relevance=True)

out='/data/workspace/cvpr/CVPR2026_preference_human_feedback_papers.xlsx'
wb.save(out)
print('Saved:', out)
print('Sheets: README | Priority('+str(len(priority))+') | Core('+str(len(high))+') | Broad('+str(len(broad_only))+')')
