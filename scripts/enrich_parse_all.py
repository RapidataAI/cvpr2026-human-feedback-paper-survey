from enrich_parse import run

enriched = run('/data/workspace/cvpr/raw_all.json',
               '/data/workspace/cvpr/matched_all.json',
               '/data/workspace/cvpr/enriched_all.json')
print('enriched:', len(enriched))
print('with institutions:', sum(1 for r in enriched if r['institutions']))
print('with companies:', sum(1 for r in enriched if r['companies']))
print('with emails:', sum(1 for r in enriched if r['emails']))
print('with ORCID:', sum(1 for r in enriched if any(v.get('orcid') for v in r['orcids'].values())))
print('with per-author affil:', sum(1 for r in enriched if r['author_affiliations']))
from collections import Counter
days = Counter(r.get('day','?') for r in enriched)
print('per day:', dict(days))
