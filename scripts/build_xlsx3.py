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

ENR = json.load(open('/data/workspace/cvpr/enriched_all.json'))      # 146 high-signal
ALL = json.load(open('/data/workspace/cvpr/matched_all.json'))       # 855 matched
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

# tag is_industry per paper
for p in ENR:
    p['is_industry'] = bool(p.get('companies'))

# sorts
def core_sort(p):
    return (not p['is_industry'], not p['hf_limitation'], not p['is_media'],
            -len(p['high_signal_terms']), -len(p.get('companies', [])))
ENR.sort(key=core_sort)
priority = [p for p in ENR if p['is_media'] and p['hf_limitation']]
industry_led = [p for p in ENR if p['is_industry'] and p['is_media']]
priority.sort(key=lambda p: (not p['is_industry'], -len(p.get('companies', [])), -len(p['high_signal_terms'])))
industry_led.sort(key=lambda p: (not p['hf_limitation'], -len(p.get('companies', [])), -len(p['high_signal_terms'])))
broad_only.sort(key=lambda p: (p['_relevance'] != 'human-eval/perception/etc.', not p['is_media']))

# styling
HDR_FILL = PatternFill('solid', fgColor='1F4E78'); HDR_FONT = Font(bold=True, color='FFFFFF')
PRI_FILL = PatternFill('solid', fgColor='FCE4D6'); IND_FILL = PatternFill('solid', fgColor='E2EFDA')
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

# ===== README =====
ws = wb.active; ws.title = 'README'
ws.column_dimensions['A'].width = 34; ws.column_dimensions['B'].width = 105
ws.cell(1, 1, 'CVPR 2026 — Preference / Human-Feedback Papers (image · video · audio) — all 3 days, industry-focused').font = TITLE_FONT
r = [3]
def line(a, b='', font=None):
    ws.cell(r[0], 1, a); cell = ws.cell(r[0], 2, b)
    if font: ws.cell(r[0], 1, a).font = font
    ws.cell(r[0], 1).alignment = TOP; cell.alignment = WRAP; r[0] += 1
line('Source', 'https://openaccess.thecvf.com/CVPR2026 (days 2026-06-05, -06, -07)')
line('Generated', str(date.today()))
line('Scope of enrichment', 'All 146 HIGH-SIGNAL papers across the 3 days. Authors, affiliations, companies, emails, ORCIDs.')
r[0] += 1
line('READING ORDER', '', H2)
line('1. Industry-led', 'Image/video/audio + ≥1 industry company. The user-requested focus set. HF-limitation papers float to the top, then by # companies.')
line('2. Priority - HF limitations', 'Media + preference term + explicit human-feedback-limitation language. Within this sheet, industry papers first.')
line('3. Core - preference & reward', 'ALL 146 high-signal papers. Sorted industry-first, then HF-limitation, then high-signal term count. Academic-only papers follow industry.')
line('4. Authors', 'One row per author (~900). Sorted with industry-affiliated authors first; green fill = industry author.')
line('5. Broad matches', 'The 709 lower-relevance hits (mostly "alignment"). Not enriched.')
r[0] += 1
line('COUNTS', '', H2)
line('Papers scanned (3 days)', str(sum(1 for _ in ALL)+sum(1 for p in json.load(open('/data/workspace/cvpr/all_papers.json')) if all(p['url']!=q['url'] for q in ALL))))
counts = {'all': 4071, 'matched': len(ALL), 'high': len(ENR),
          'high_media': sum(1 for p in ENR if p['is_media']),
          'high_media_industry': len(industry_led),
          'priority': len(priority),
          'broad': len(broad_only)}
line('Total papers on listings', str(counts['all']))
line('Match ≥1 of 23 terms', str(counts['matched']))
line('→ high-signal (preference/reward/RLHF/judge)', str(counts['high']))
line('→ → image/video/audio', str(counts['high_media']))
line('→ → → with industry company (Industry-led)', str(counts['high_media_industry']))
line('→ → → with HF-limitation (Priority)', str(counts['priority']))
line('Broad-only', str(counts['broad']))
r[0] += 1
line('DATA SOURCES', '', H2)
line('Authors', 'CVF citation_author metadata. Complete.')
line('Affiliations / Companies', 'Parsed from each paper\'s PDF first page (141/146 parsed). "Companies" = industry (non-academic) affiliations, flagged by known-name list + corporate suffix. Raw header is shown for verification.')
line('Emails', 'PDF first page where printed (78/146). Per-author email only when local-part matches surname.')
line('ORCID / profile', 'Matched via OpenAlex (64/146 papers have ≥1 ORCID).')
line('Project / homepage URLs', 'Any URL printed on the PDF first page.')
r[0] += 1
line('CAVEATS', '', H2)
line('• LinkedIn not included', 'Not reliably/verifiably findable programmatically; ORCID / OpenAlex / project pages used instead.')
line('• Affiliation parsing is best-effort', 'PDF headers vary; ~5/146 didn\'t parse cleanly. Cross-check the Affiliation header (raw) column.')
line('• Per-author affiliation', 'Mapped via superscript markers where layout allows (97/146). Where blank, use the Paper institutions column.')
line('• Company flag is heuristic', 'Known names + corporate suffixes. Some name variants weren\'t merged (e.g. "Shanghai AI Lab" vs "Shanghai Artificial Intelligence Laboratory").')
line('• "alignment" is noisy', 'In CV, mostly geometric / cross-modal alignment ≠ preference alignment. Isolated to the Broad sheet.')

# per-paper sheet columns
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
        # row fill: industry green, hf-limitation peach (peach wins to highlight focus)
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
                p.get('raw_header', '')[:700],
                p['abstract'], 'link', 'PDF']
        links = {17: p['url']}
        if p.get('pdf_url'): links[18] = p['pdf_url']
        else: vals[17] = '—'
        out.append((vals, fill, links))
    return out

sheet(wb, 'Industry-led', PAPER_COLS, paper_rows(industry_led))
sheet(wb, 'Priority - HF limitations', PAPER_COLS, paper_rows(priority))
sheet(wb, 'Core - preference & reward', PAPER_COLS, paper_rows(ENR))

# ===== Authors sheet =====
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
            'vals': [None, p.get('day','—'), a, p['title'],
                     'Y' if is_ind_author else 'N',
                     '; '.join(mapped) or '—', '; '.join(acomp) or '—',
                     '; '.join(p.get('institutions', [])) or '—', '; '.join(pcomp) or '—',
                     author_email(a, emails) or '—', orcid_disp,
                     'profile' if oa else '—', 'link'],
            'orcid_url': orc.get('orcid'), 'openalex': oa, 'paper_url': p['url'],
        }
        arows_unsorted.append(row)

# sort: industry author first, then industry paper, then hf-limitation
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

# ===== Broad =====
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
print(f'Industry-led {len(industry_led)} | Priority {len(priority)} | Core {len(ENR)} | Authors {len(arows)} | Broad {len(broad_only)}')
