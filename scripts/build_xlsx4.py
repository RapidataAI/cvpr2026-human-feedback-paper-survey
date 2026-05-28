"""Adds a 'Feedback-loop & HF speed' sheet on top of the existing 3-day workbook.
Reuses the rendering helpers and data from build_xlsx3 logic. This is a focused
deliverable for: papers complaining about HF acquisition speed/cost, and papers
that build feedback loops in post-training."""
import json, re
from collections import Counter
from datetime import date
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
import unicodedata

def clean_xml(v):
    if not isinstance(v, str): return v
    return ILLEGAL_CHARACTERS_RE.sub('', unicodedata.normalize('NFKC', v))

ENR = json.load(open('/data/workspace/cvpr/enriched_all.json'))
ALL = json.load(open('/data/workspace/cvpr/matched_all.json'))
FL = json.load(open('/data/workspace/cvpr/feedback_loop_papers.json'))   # 22 deep-read papers
broad_only = [p for p in ALL if not p['has_high_signal']]
BROAD_RELEVANT = {'human evaluation','human perception','subjective evaluation','evaluation benchmark','annotator'}
for p in broad_only:
    na = [t for t in p['matched_terms'] if t != 'alignment']
    p['_relevance'] = 'human-eval/perception/etc.' if any(t in BROAD_RELEVANT for t in na) else 'alignment-only'

def norm(t): return re.sub(r'[^a-z0-9]', '', (t or '').lower())
def author_email(author, emails):
    sur = author.split()[-1].lower()
    for e in emails:
        if sur and sur in e.split('@')[0].lower(): return e
    return ''

for p in ENR: p['is_industry'] = bool(p.get('companies'))

def core_sort(p):
    return (not p['is_industry'], not p['hf_limitation'], not p['is_media'],
            -len(p['high_signal_terms']), -len(p.get('companies', [])))
ENR.sort(key=core_sort)
priority = [p for p in ENR if p['is_media'] and p['hf_limitation']]
industry_led = [p for p in ENR if p['is_industry'] and p['is_media']]
priority.sort(key=lambda p: (not p['is_industry'], -len(p.get('companies', [])), -len(p['high_signal_terms'])))
industry_led.sort(key=lambda p: (not p['hf_limitation'], -len(p.get('companies', [])), -len(p['high_signal_terms'])))
broad_only.sort(key=lambda p: (p['_relevance'] != 'human-eval/perception/etc.', not p['is_media']))

HDR_FILL = PatternFill('solid', fgColor='1F4E78'); HDR_FONT = Font(bold=True, color='FFFFFF')
PRI_FILL = PatternFill('solid', fgColor='FCE4D6'); IND_FILL = PatternFill('solid', fgColor='E2EFDA')
FL_FILL  = PatternFill('solid', fgColor='FFF2CC')  # focus highlight
TITLE_FONT = Font(bold=True, size=16, color='1F4E78'); H2 = Font(bold=True, size=12, color='1F4E78')
WRAP = Alignment(wrap_text=True, vertical='top'); TOP = Alignment(vertical='top')
CTR = Alignment(horizontal='center', vertical='top'); LINK = Font(color='0563C1', underline='single')
thin = Side(style='thin', color='D9D9D9'); BORDER = Border(thin, thin, thin, thin)

def sheet(wb, name, cols, rows_data, freeze='A2'):
    ws = wb.create_sheet(name)
    for c, (h, w, _) in enumerate(cols, 1):
        cell = ws.cell(1, c, h); cell.fill = HDR_FILL; cell.font = HDR_FONT
        cell.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center'); cell.border = BORDER
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.freeze_panes = freeze; ws.row_dimensions[1].height = 30
    for r, (vals, fill, links) in enumerate(rows_data, 2):
        for c, v in enumerate(vals, 1):
            cell = ws.cell(r, c, clean_xml(v)); cell.border = BORDER
            al = cols[c-1][2]
            cell.alignment = WRAP if al == 'wrap' else (CTR if al == 'center' else TOP)
            if fill: cell.fill = fill
            if c in links and v not in ('', '—', None):
                cell.hyperlink = links[c]; cell.font = LINK
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(rows_data)+1}"
    return ws

wb = Workbook()

# README ----------------------------------------------------------
ws = wb.active; ws.title = 'README'
ws.column_dimensions['A'].width = 34; ws.column_dimensions['B'].width = 105
ws.cell(1, 1, 'CVPR 2026 — Preference / Human-Feedback Papers — 3-day, industry-focused + HF-speed deep-dive').font = TITLE_FONT
r = [3]
def line(a, b='', font=None):
    ws.cell(r[0], 1, a); cell = ws.cell(r[0], 2, b)
    if font: ws.cell(r[0], 1, a).font = font
    ws.cell(r[0], 1).alignment = TOP; cell.alignment = WRAP; r[0] += 1
line('Source', 'https://openaccess.thecvf.com/CVPR2026 (days 2026-06-05, -06, -07)')
line('Generated', str(date.today()))
r[0] += 1
line('READING ORDER', '', H2)
line('1. Feedback-loop & HF speed', 'NEW. Papers that explicitly complain about the speed/cost of acquiring human feedback, build a post-training feedback loop, or propose an automated/verifiable alternative. Includes evidence sentences pulled from the full PDFs.')
line('2. Industry-led', '55 image/video/audio papers with ≥1 industry company.')
line('3. Priority - HF limitations', '31 media + preference + HF-limitation language papers.')
line('4. Core - preference & reward', 'All 146 high-signal papers, industry-first.')
line('5. Authors', '~1,080 author rows, industry first.')
line('6. Broad matches', '709 lower-relevance hits (mostly alignment).')
r[0] += 1
line('FEEDBACK-LOOP SHEET — HOW IT WAS BUILT', '', H2)
line('Filter', 'For each of the 146 high-signal papers I downloaded the full PDF, extracted ALL pages, and searched for sentences where a human-acquisition token (human feedback, preference data, annotator, manual annotation, user study, RLHF, etc.) co-occurs with a SPEED cue (slow, costly, time-consuming, bottleneck, scarcity, prohibitive, etc.), a LOOP cue (feedback loop, iterative, online, post-training, self-improving, continual, co-evolve, in-the-loop), or an ALTERNATIVE cue (verifiable reward, model-as-judge, automated annotation, AI feedback, synthetic preference).')
line('Primary signal', 'A sentence passes the primary filter only if the speed/loop/alt cue ties to a tight HF-acquisition token in the SAME sentence (rules out training-convergence "fast" or sampling-throughput "throughput" false positives).')
line('Categories', 'complains-about-speed/cost | builds-feedback-loop | proposes-alternative-to-HF — each derived from primary-signal sentences only.')
line('Score', 'Roughly 3×(primary-signal sentences) + (secondary-signal sentences). Sorted by score, then industry-first.')
line('Counts', '32 candidates deep-read → 22 papers with confirmed primary signal.')
r[0] += 1
line('COUNTS (overall)', '', H2)
line('Papers across all 3 days', '4,071')
line('Match ≥1 of 23 terms', str(len(ALL)))
line('→ high-signal', str(len(ENR)))
line('→ → image/video/audio', str(sum(1 for p in ENR if p['is_media'])))
line('→ → → with industry company', str(len(industry_led)))
line('→ → → with HF-limitation', str(len(priority)))
line('→ → → deep-read for feedback-loop/HF-speed', str(len(FL)))

# Feedback-loop & HF speed --------------------------------------------------
FL_COLS = [
    ('#', 4, 'center'), ('Day', 11, 'center'), ('Title', 38, 'wrap'),
    ('Authors', 30, 'wrap'), ('Industry?', 10, 'center'), ('Companies', 24, 'wrap'),
    ('Categories', 24, 'wrap'), ('Primary signals', 9, 'center'), ('Score', 7, 'center'),
    ('Evidence 1 (from full PDF)', 60, 'wrap'),
    ('Evidence 2', 50, 'wrap'),
    ('Evidence 3', 44, 'wrap'),
    ('Abstract', 60, 'wrap'),
    ('Paper URL', 10, 'center'), ('PDF', 8, 'center'),
]
flrows = []
for i, r in enumerate(FL, 1):
    ev = r['evidence']
    ev1 = ev[0][0] if len(ev) >= 1 else ''
    ev2 = ev[1][0] if len(ev) >= 2 else ''
    ev3 = ev[2][0] if len(ev) >= 3 else ''
    fill = FL_FILL if r['is_industry'] else None
    vals = [i, r['day'], r['title'], '; '.join(r['authors'][:8]) + (' …' if len(r['authors']) > 8 else ''),
            'Y' if r['is_industry'] else 'N', '; '.join(r['companies']) or '—',
            ' | '.join(r['categories']) or '—', r['primary_count'], r['score'],
            ev1, ev2, ev3, r['abstract'], 'link', 'PDF']
    links = {14: r['url']}
    if r.get('pdf_url'): links[15] = r['pdf_url']
    else: vals[14] = '—'
    flrows.append((vals, fill, links))
sheet(wb, 'Feedback-loop & HF speed', FL_COLS, flrows)

# per-paper sheets (same as v1.2) --------------------------------------------
PAPER_COLS = [
    ('#', 4, 'center'), ('Day', 11, 'center'), ('Title', 40, 'wrap'), ('Authors', 38, 'wrap'),
    ('Industry?', 8, 'center'), ('Companies (industry)', 26, 'wrap'), ('All institutions', 32, 'wrap'),
    ('Emails (from PDF)', 24, 'wrap'), ('Project / homepage URL', 24, 'wrap'),
    ('Media', 10, 'center'), ('Matched terms', 22, 'wrap'), ('High-signal terms', 22, 'wrap'),
    ('HF-limitation?', 12, 'center'), ('HF-limitation evidence', 42, 'wrap'),
    ('Affiliation header (raw)', 42, 'wrap'), ('Abstract', 70, 'wrap'),
    ('Paper URL', 9, 'center'), ('PDF', 8, 'center'),
]
def paper_rows(papers):
    out = []
    for i, p in enumerate(papers, 1):
        fill = PRI_FILL if p['hf_limitation'] else (IND_FILL if p['is_industry'] else None)
        vals = [i, p.get('day','—'), p['title'], '; '.join(p.get('authors', [])),
                'Y' if p['is_industry'] else 'N',
                '; '.join(p.get('companies', [])) or '—',
                '; '.join(p.get('institutions', [])) or '—',
                ', '.join(p.get('emails', [])) or '—',
                '  '.join(p.get('urls', [])) or '—',
                ', '.join(p['media_modalities']) or '—',
                ', '.join(p['matched_terms']),
                ', '.join(p['high_signal_terms']) or '—',
                'Yes' if p['hf_limitation'] else 'No',
                p['hf_limitation_evidence'] or '',
                p.get('raw_header', '')[:700], p['abstract'], 'link', 'PDF']
        links = {17: p['url']}
        if p.get('pdf_url'): links[18] = p['pdf_url']
        else: vals[17] = '—'
        out.append((vals, fill, links))
    return out

sheet(wb, 'Industry-led', PAPER_COLS, paper_rows(industry_led))
sheet(wb, 'Priority - HF limitations', PAPER_COLS, paper_rows(priority))
sheet(wb, 'Core - preference & reward', PAPER_COLS, paper_rows(ENR))

# Authors sheet -------------------------------------------------------------
AUTH_COLS = [
    ('#', 4, 'center'), ('Day', 11, 'center'), ('Author', 22, 'wrap'), ('Paper', 36, 'wrap'),
    ('Industry author?', 13, 'center'), ('Author affiliation (mapped)', 28, 'wrap'),
    ('Author company', 22, 'wrap'), ('Paper institutions (all)', 28, 'wrap'),
    ('Paper companies', 22, 'wrap'), ('Email', 24, 'wrap'),
    ('ORCID', 19, 'center'), ('OpenAlex profile', 14, 'center'), ('Paper URL', 9, 'center'),
]
arows_unsorted = []
for p in ENR:
    emails = p.get('emails', []); pcomp = p.get('companies', [])
    for a in p.get('authors', []):
        orc = p.get('orcids', {}).get(a, {}) or {}
        mapped = p.get('author_affiliations', {}).get(a) or []
        acomp = [m for m in mapped if any(norm(c) in norm(m) or norm(m) in norm(c) for c in pcomp)]
        is_ind_author = bool(acomp)
        orcid_disp = (orc.get('orcid') or '').replace('https://orcid.org/', '') or '—'
        oa = orc.get('openalex') or ''
        row = {
            'is_ind_author': is_ind_author, 'is_ind_paper': bool(pcomp), 'hf': p['hf_limitation'],
            'vals': [None, p.get('day','—'), a, p['title'], 'Y' if is_ind_author else 'N',
                     '; '.join(mapped) or '—', '; '.join(acomp) or '—',
                     '; '.join(p.get('institutions', [])) or '—', '; '.join(pcomp) or '—',
                     author_email(a, emails) or '—', orcid_disp,
                     'profile' if oa else '—', 'link'],
            'orcid_url': orc.get('orcid'), 'openalex': oa, 'paper_url': p['url']}
        arows_unsorted.append(row)
arows_unsorted.sort(key=lambda x: (not x['is_ind_author'], not x['is_ind_paper'], not x['hf']))
arows = []
for n, x in enumerate(arows_unsorted, 1):
    x['vals'][0] = n
    fill = IND_FILL if x['is_ind_author'] else None
    links = {13: x['paper_url']}
    if x['orcid_url']: links[11] = x['orcid_url']
    if x['openalex']: links[12] = x['openalex']
    arows.append((x['vals'], fill, links))
sheet(wb, 'Authors', AUTH_COLS, arows)

# Broad ---------------------------------------------------------------------
BROAD_COLS = [('#', 4, 'center'), ('Day', 11, 'center'), ('Title', 50, 'wrap'),
    ('Relevance', 22, 'center'), ('Media', 10, 'center'), ('Matched terms', 28, 'wrap'),
    ('HF-limitation?', 12, 'center'), ('Abstract', 78, 'wrap'), ('URL', 9, 'center')]
brows = []
for i, p in enumerate(broad_only, 1):
    vals = [i, p.get('day','—'), p['title'], p['_relevance'], ', '.join(p['media_modalities']) or '—',
            ', '.join(p['matched_terms']), 'Yes' if p['hf_limitation'] else 'No', p['abstract'], 'link']
    brows.append((vals, None, {9: p['url']}))
sheet(wb, 'Broad matches', BROAD_COLS, brows)

out = '/data/workspace/cvpr/CVPR2026_preference_human_feedback_papers.xlsx'
wb.save(out)
print('Saved', out)
print(f'Feedback-loop {len(FL)} | Industry {len(industry_led)} | Priority {len(priority)} | Core {len(ENR)} | Authors {len(arows)} | Broad {len(broad_only)}')
