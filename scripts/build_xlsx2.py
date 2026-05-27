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

ENR = json.load(open('/data/workspace/cvpr/enriched.json'))          # 51 high-signal, enriched
ALL = json.load(open('/data/workspace/cvpr/matched.json'))           # 281 matched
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
def author_aff(p, a):
    aff = p.get('author_affiliations', {}).get(a)
    return '; '.join(aff) if aff else ''

# sort
def sortkey(p): return (not p['hf_limitation'], not p['is_media'], -len(p['high_signal_terms']))
ENR.sort(key=sortkey)
priority = [p for p in ENR if p['is_media'] and p['hf_limitation']]
broad_only.sort(key=lambda p: (p['_relevance'] != 'human-eval/perception/etc.', not p['is_media']))

# ---- styling ----
HDR_FILL = PatternFill('solid', fgColor='1F4E78'); HDR_FONT = Font(bold=True, color='FFFFFF')
PRI_FILL = PatternFill('solid', fgColor='FCE4D6'); COMP_FILL = PatternFill('solid', fgColor='E2EFDA')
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
            al = cols[c-1][2]; cell.alignment = WRAP if al == 'wrap' else (CTR if al == 'center' else TOP)
            if fill: cell.fill = fill
            if c in links and v not in ('', '—', None):
                cell.hyperlink = links[c]; cell.font = LINK
    ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(rows_data)+1}"
    return ws

wb = Workbook()

# ================= README =================
ws = wb.active; ws.title = 'README'
ws.column_dimensions['A'].width = 32; ws.column_dimensions['B'].width = 100
ws.cell(1, 1, 'CVPR 2026 — Preference / Human-Feedback Papers + Author & Affiliation Enrichment').font = TITLE_FONT
r = [3]
def line(a, b='', font=None):
    ws.cell(r[0], 1, a); cell = ws.cell(r[0], 2, b)
    if font: ws.cell(r[0], 1, a).font = font
    ws.cell(r[0], 1).alignment = TOP; cell.alignment = WRAP; r[0] += 1
line('Source', 'https://openaccess.thecvf.com/CVPR2026?day=2026-06-05')
line('Generated', str(date.today()))
line('Scope of enrichment', 'The 51 HIGH-SIGNAL papers (preference / reward / RLHF / DPO / judge). Authors, affiliations, companies, emails and ORCIDs added for these.')
r[0] += 1
line('SHEETS', '', H2)
line('1. Priority - HF limitations', '11 papers: image/video/audio + preference term + explicit human-feedback-limitation language. Enriched.')
line('2. Core - preference & reward', 'All 51 high-signal papers, enriched with authors / companies / institutions / emails / URLs. Peach = HF-limitation.')
line('3. Authors (Core 51)', 'ONE ROW PER AUTHOR (~330 rows): author, paper, affiliation, company, email, ORCID, profile link. Green = industry author.')
line('4. Broad matches', 'The 230 lower-relevance hits (mostly geometric "alignment"). NOT enriched (out of scope).')
r[0] += 1
line('WHERE THE DATA COMES FROM', '', H2)
line('Authors', 'CVF citation_author metadata — reliable & complete.')
line('Affiliations / Companies', "Parsed from each paper's PDF first page (49/51 parsed). 'Companies' = industry (non-academic) affiliations, flagged heuristically. The raw affiliation header is included in the Core sheet so you can verify.")
line('Emails', 'From the PDF first page where printed (26/51 papers). In the Authors sheet an email is shown against an author only when its local-part matches the surname; otherwise left blank (not guessed).')
line('ORCID / profile', 'Matched via the OpenAlex API (23/51 papers have ≥1 ORCID). ORCID + OpenAlex profile links given.')
line('Project / homepage URLs', 'Any URL printed on the PDF first page (often a project page or first-author GitHub).')
r[0] += 1
line('CAVEATS', '', H2)
line('• LinkedIn not included', 'By request we skipped LinkedIn (not reliably/verifiably findable programmatically; high name-collision risk). ORCID / OpenAlex / project pages are provided instead.')
line('• Affiliation parsing is best-effort', 'PDF headers vary; ~2 papers did not parse cleanly and a few institution strings may be imperfect. Always cross-check against the "Affiliation header (raw)" column.')
line('• Per-author affiliation', 'Mapped from author superscripts where the layout allowed (36/51 papers). Where blank, use the paper-level Institutions/Companies columns.')
line('• Company flag is heuristic', 'Based on known company names + corporate suffixes (Inc/Ltd/etc.). Research institutes / national labs are treated as non-company.')

# ================= per-paper sheets =================
PAPER_COLS = [
    ('#', 4, 'center'), ('Title', 42, 'wrap'), ('Authors', 40, 'wrap'),
    ('Companies (industry)', 26, 'wrap'), ('All institutions', 34, 'wrap'),
    ('Emails (from PDF)', 26, 'wrap'), ('Project / homepage URL', 26, 'wrap'),
    ('Media', 11, 'center'), ('Matched terms', 24, 'wrap'), ('High-signal terms', 22, 'wrap'),
    ('HF-limitation?', 12, 'center'), ('HF-limitation evidence', 46, 'wrap'),
    ('Affiliation header (raw)', 46, 'wrap'), ('Abstract', 70, 'wrap'),
    ('Paper URL', 11, 'center'), ('PDF', 9, 'center'),
]
def paper_rows(papers):
    out = []
    for i, p in enumerate(papers, 1):
        fill = PRI_FILL if p['hf_limitation'] else None
        vals = [i, p['title'], '; '.join(p.get('authors', [])),
                '; '.join(p.get('companies', [])) or '—', '; '.join(p.get('institutions', [])) or '—',
                ', '.join(p.get('emails', [])) or '—', '  '.join(p.get('urls', [])) or '—',
                ', '.join(p['media_modalities']) or '—', ', '.join(p['matched_terms']),
                ', '.join(p['high_signal_terms']) or '—', 'Yes' if p['hf_limitation'] else 'No',
                p['hf_limitation_evidence'] or '', p.get('raw_header', '')[:700],
                p['abstract'], 'link', 'PDF']
        links = {15: p['url']}
        if p.get('pdf_url'): links[16] = p['pdf_url']
        else: vals[15] = '—'
        out.append((vals, fill, links))
    return out

sheet(wb, 'Priority - HF limitations', PAPER_COLS, paper_rows(priority))
sheet(wb, 'Core - preference & reward', PAPER_COLS, paper_rows(ENR))

# ================= Authors sheet =================
AUTH_COLS = [
    ('#', 4, 'center'), ('Author', 22, 'wrap'), ('Paper', 38, 'wrap'),
    ('Author affiliation (mapped)', 28, 'wrap'), ('Author company', 20, 'wrap'),
    ('Paper institutions (all)', 30, 'wrap'), ('Paper companies', 22, 'wrap'),
    ('Email', 25, 'wrap'), ('ORCID', 19, 'center'), ('OpenAlex profile', 15, 'center'),
    ('Paper URL', 10, 'center'),
]
arows = []; n = 0
for p in ENR:
    emails = p.get('emails', []); pcomp = p.get('companies', [])
    for a in p.get('authors', []):
        n += 1
        orc = p.get('orcids', {}).get(a, {}) or {}
        mapped = p.get('author_affiliations', {}).get(a) or []
        aff = '; '.join(mapped)
        # per-author company = mapped affiliations that are flagged companies for this paper
        acomp = [m for m in mapped if any(norm(c) in norm(m) or norm(m) in norm(c) for c in pcomp)]
        fill = COMP_FILL if acomp else None
        orcid = (orc.get('orcid') or '').replace('https://orcid.org/', '') or '—'
        oa = orc.get('openalex') or ''
        vals = [n, a, p['title'], aff or '—', '; '.join(acomp) or '—',
                '; '.join(p.get('institutions', [])) or '—', '; '.join(pcomp) or '—',
                author_email(a, emails) or '—', orcid, 'profile' if oa else '—', 'link']
        links = {11: p['url']}
        if orc.get('orcid'): links[9] = orc['orcid']
        if oa: links[10] = oa
        arows.append((vals, fill, links))
sheet(wb, 'Authors (Core 51)', AUTH_COLS, arows)

# ================= Broad (unchanged, unenriched) =================
BROAD_COLS = [('#', 4, 'center'), ('Title', 52, 'wrap'), ('Relevance', 22, 'center'),
    ('Media', 11, 'center'), ('Matched terms', 30, 'wrap'), ('HF-limitation?', 12, 'center'),
    ('Abstract', 80, 'wrap'), ('URL', 11, 'center')]
brows = []
for i, p in enumerate(broad_only, 1):
    vals = [i, p['title'], p['_relevance'], ', '.join(p['media_modalities']) or '—',
            ', '.join(p['matched_terms']), 'Yes' if p['hf_limitation'] else 'No', p['abstract'], 'link']
    brows.append((vals, None, {8: p['url']}))
sheet(wb, 'Broad matches', BROAD_COLS, brows)

out = '/data/workspace/cvpr/CVPR2026_preference_human_feedback_papers.xlsx'
wb.save(out)
print('Saved', out)
print('Priority', len(priority), '| Core', len(ENR), '| Authors', len(arows), '| Broad', len(broad_only))
