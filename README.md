# CVPR 2026 — Preference / Human-Feedback Paper Survey (image · video · audio)

A filtered survey of CVPR 2026 papers that use **human preference / RLHF / DPO / reward
modeling / human evaluation** terminology, focused on **image, video, and audio models** —
now enriched with **authors, affiliations, companies, emails and ORCIDs**.

## 📥 Download

- **Spreadsheet:** [`CVPR2026_preference_human_feedback_papers.xlsx`](./CVPR2026_preference_human_feedback_papers.xlsx)
  (or grab it from the [latest release](../../releases/latest))

## What's inside the workbook

| Sheet | Contents |
|---|---|
| **README** | Methodology, counts, data sources, caveats |
| **Priority - HF limitations** | Image/video/audio + preference term + explicit **human-feedback-limitation** language (the "focus first" set). Enriched. |
| **Core - preference & reward** | All 51 high-signal papers (RLHF/DPO/preference/reward/judge), enriched with **authors / companies / institutions / emails / URLs**; peach rows = HF-limitation |
| **Authors (Core 51)** | **One row per author** (~400): author, paper, affiliation, company, email, ORCID, OpenAlex profile. Green = industry author |
| **Broad matches** | The 230 lower-relevance hits (mostly geometric "alignment"); not enriched |

## Headline numbers

| | Count |
|---|---|
| Papers on the page (day 2026-06-05) | 1,323 |
| Match ≥1 of the 23 terms | 281 |
| → high-signal (preference/reward/RLHF/judge) | 51 |
| → → image/video/audio | 45 |
| → → → with human-feedback limitations (Priority) | 11 |
| Broad-only (mostly "alignment") | 230 |

## Method

1. Scraped the [CVPR 2026 listing](https://openaccess.thecvf.com/CVPR2026?day=2026-06-05) for all paper titles + URLs.
2. Fetched each paper's page and extracted the abstract (1,323/1,323, 0 missing).
3. Matched the 23 terms across **title + abstract** (regex, word-boundary / phrase aware).
4. Classified modality (image/video/audio/3D/text) and flagged human-feedback-limitation
   language (a human/annotation/preference token co-occurring with a limitation cue —
   expensive, scarce, noisy, subjective, hard-to-scale — in the same sentence).
5. Ranked: HF-limitation first, then high-signal, then media.

### Author & affiliation enrichment (the 51 high-signal papers)

6. Pulled the ordered author list from CVF `citation_author` metadata (complete).
7. Downloaded each PDF and parsed the **first-page header** for institutions, emails and
   project/homepage URLs. "Companies" = industry (non-academic) affiliations, flagged
   heuristically. Per-author affiliation is mapped via author superscripts where the layout allows.
8. Matched authors to **OpenAlex** for **ORCID** + profile links.

## Caveats

- **Title + abstract only** for term matching — full PDF bodies were not parsed, so body-only term uses are missed.
- **"alignment" is noisy** in CV (geometric / cross-modal alignment ≠ preference alignment) — isolated to the Broad sheet.
- **HF-limitation is heuristic** — verify via the evidence column.
- **Affiliation parsing is best-effort** — PDF headers vary; ~2/51 didn't parse cleanly and some strings may be imperfect. Cross-check the *Affiliation header (raw)* column.
- **Emails** are shown per-author only when the local-part matches the surname (not guessed). Present for 26/51 papers; ORCIDs for 23/51.
- **No LinkedIn** — not reliably/verifiably findable programmatically; ORCID / OpenAlex / project pages are provided instead.
- **Single day** — only `day=2026-06-05`.

## Reproduce

```bash
python3 scripts/fetch_abstracts.py   # title+abstract for every paper -> papers_with_abstracts.json
python3 scripts/match.py             # term matching -> matched.json
python3 scripts/classify.py          # modality + HF-limitation flags
python3 scripts/enrich_fetch.py      # authors + PDF page-1 text + OpenAlex ORCIDs -> raw.json
python3 scripts/enrich_parse.py      # parse affiliations/companies/emails/URLs -> enriched.json
python3 scripts/build_xlsx2.py       # -> CVPR2026_preference_human_feedback_papers.xlsx
```
