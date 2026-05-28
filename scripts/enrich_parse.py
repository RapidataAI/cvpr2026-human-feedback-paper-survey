import json, re

FREE_MAIL = {'gmail.com','163.com','qq.com','126.com','outlook.com','hotmail.com','foxmail.com',
             'yahoo.com','icloud.com','sina.com','139.com','mail.com','protonmail.com'}

# keyword -> canonical company label (for scanning the header text)
COMPANY_MAP = {
 'google deepmind':'Google DeepMind','deepmind':'Google DeepMind','google research':'Google Research',
 'google':'Google','adobe':'Adobe','meituan':'Meituan','alibaba':'Alibaba Group','amap':'AMAP (Alibaba)',
 'oppo':'OPPO','sensetime':'SenseTime','tencent':'Tencent','bytedance':'ByteDance','tiktok':'TikTok/ByteDance',
 'microsoft':'Microsoft','meta ai':'Meta','meta':'Meta','facebook':'Meta','nvidia':'NVIDIA','amazon':'Amazon',
 'apple':'Apple','huawei':'Huawei','baidu':'Baidu','kuaishou':'Kuaishou','xiaomi':'Xiaomi','samsung':'Samsung',
 'intel':'Intel','ibm':'IBM','snap inc':'Snap Inc.','snap':'Snap Inc.','ant group':'Ant Group','netflix':'Netflix',
 'qualcomm':'Qualcomm','sony':'Sony','bosch':'Bosch','openai':'OpenAI','netease':'NetEase','vivo':'vivo',
 'lenovo':'Lenovo','megvii':'Megvii','horizon robotics':'Horizon Robotics','zhipu':'Zhipu AI',
 'stepfun':'StepFun','xiaohongshu':'Xiaohongshu','pixocial':'Pixocial','kling':'Kling/Kuaishou',
 'wechat':'WeChat (Tencent)','hunyuan':'Tencent Hunyuan','teleai':'TeleAI (China Telecom)',
 'china telecom':'China Telecom','shanghai ai lab':'Shanghai AI Laboratory',
 'shanghai artificial intelligence':'Shanghai AI Laboratory','pengcheng':'Pengcheng Laboratory',
 'iflytek':'iFlytek','transsion':'Transsion'}
COMPANY_RX = [(re.compile(r'\b'+re.escape(k)+r'\b', re.I), v)
              for k, v in sorted(COMPANY_MAP.items(), key=lambda x: -len(x[0]))]
def company_in(text):
    out = []
    for rx, v in COMPANY_RX:
        if rx.search(text) and v not in out:
            out.append(v)
    return out
CORP_SUFFIX = re.compile(r'\b(inc\.?|ltd\.?|llc|gmbh|corp\.?|corporation|technologies|technology co|co\.,? ?ltd|company)\b', re.I)
ACADEMIC = re.compile(r'(univ|institut|college|academ|laborator|polytechnic|a\*star|cnrs|max planck|riken)|\btech\b|\bschool\b|\bnormal\b', re.I)

def clean(s): return re.sub(r'\s+', ' ', s).strip(' ,;·')

_KEEP = {'research','technology','university','intelligence','computing','sciences','science',
         'engineering','systems','laboratory','institute','college','center','centre','group','lab','labs'}
def clean_inst(nm):
    nm = clean(nm)
    nm = re.sub(r'[\d∗*†‡§·•]+$', '', nm).strip(' ,;·')  # trailing markers / digits / symbols
    # strip trailing email-local-part-like lowercase tokens that leaked in (e.g. "Institute qiaosiyijoyies")
    while True:
        m = re.search(r'\s+([a-z][a-zA-Z0-9._\-]{3,})$', nm)
        if m and m.group(1).lower() not in _KEEP:
            nm = nm[:m.start()].strip(' ,;·')
        else:
            break
    return nm

def is_company(inst):
    if company_in(inst): return True
    if ACADEMIC.search(inst): return False
    if CORP_SUFFIX.search(inst): return True
    return False

def parse_header(text, authors):
    cuts = [m.start() for m in re.finditer(r'\bAbstract\b|\bFigure\s*1[\.\:]|\n1\.?\s*Introduction', text)]
    head = text[:min(cuts)] if cuts else text[:1600]

    emails = set(re.findall(r'[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}', head))
    for grp, dom in re.findall(r'\{([^}@]+)\}@([A-Za-z0-9.\-]+\.[A-Za-z]{2,})', head):
        for loc in re.split(r'[,;\s]+', grp):
            if loc: emails.add(f'{loc}@{dom}')
    emails = sorted(e.strip(' ,.') for e in emails)
    domains = sorted({e.split('@')[1].lower() for e in emails if e.split('@')[1].lower() not in FREE_MAIL})
    urls = sorted(set(re.findall(r'https?://[^\s,)}\]]+', head)) |
                  set('https://'+u for u in re.findall(r'(?<!@)\b([a-z0-9\-]+\.github\.io/[^\s,)}\]]*)', head)))
    urls = [u for u in urls if 'doi.org' not in u and 'creativecommons' not in u]

    insts = []
    # numbered institution run: a digit immediately followed by Uppercase (1HKUST 2FDU / 1Adobe Research 2UC,...)
    run = re.search(r'(?<![A-Za-z0-9.,])([1-9])\s?(?=[A-Z])', head)
    if run:
        block = head[run.start():]
        block = re.split(r'[∗†‡§]|Equal\b|Corresponding\b|Project\s*page|http|\{|@', block, flags=re.I)[0]
        for num, name in re.findall(r'([1-9])\s?([^0-9]+?)(?=\s*[1-9]\s?[A-Z]|$)', block):
            nm = clean(name)
            if 2 <= len(nm) <= 70 and not nm.isdigit():
                insts.append((num, nm))
    if not insts:  # block style: keyword/company lines
        for l in [x.strip() for x in head.split('\n') if x.strip()]:
            ll = l.lower()
            if '@' in l or 'http' in ll or 'github' in ll or l.startswith('/') or len(l) > 90: continue
            if ACADEMIC.search(l) or CORP_SUFFIX.search(l) or any(k in l.lower() for k in COMPANY_MAP):
                insts.append((None, clean(l)))

    DATASETish = re.compile(r'(TED-?Talks|\bTalks\b|Benchmark|\bBench\b|\bDataset\b|\bv\d\b)', re.I)
    inst_names, seen = [], set()
    for _, nm in insts:
        nm = clean_inst(nm)
        if len(nm) >= 3 and nm.lower() not in seen and not DATASETish.search(nm):
            seen.add(nm.lower()); inst_names.append(nm)
    # known-company scan over the affiliation zone only (catches embedded names like
    # "Google DeepMind"); limited to the top to avoid matching dataset/figure names lower down
    companies = [i for i in inst_names if is_company(i)]
    for canon in company_in(head[:210]):
        if not any(canon.lower() in c.lower() or c.lower() in canon.lower() for c in companies):
            companies.append(canon)
    # dedupe companies
    cseen, comp = set(), []
    for c in companies:
        if c.lower() not in cseen: cseen.add(c.lower()); comp.append(c)

    author_aff = {}
    if insts and insts[0][0] is not None:
        mm = {n: nm for n, nm in insts}
        seg = head[:run.start()] if run else head
        for a in authors:
            sur = a.split()[-1]
            m = re.search(re.escape(sur) + r'\s*([0-9,\s]+?)(?=[A-Za-z∗*†‡§]|$)', seg)
            if m:
                affs = [mm[n] for n in re.findall(r'[1-9]', m.group(1)) if n in mm]
                if affs: author_aff[a] = affs
    return {'institutions': inst_names, 'companies': comp, 'emails': emails, 'email_domains': domains,
            'urls': urls, 'author_affiliations': author_aff, 'raw_header': clean(head)[:1400]}

def norm(t): return re.sub(r'[^a-z0-9]', '', t.lower())
def match_orcid(authors, orc):
    keys = {norm(k): v for k, v in (orc or {}).items()}
    out = {}
    for a in authors:
        v = keys.get(norm(a))
        if not v:
            for k, vv in keys.items():
                if norm(a.split()[-1]) in k and norm(a.split()[0])[:1] == (k[:1] or ''):
                    v = vv; break
        out[a] = v or {'orcid': None, 'openalex': None}
    return out

def run(raw_path, matched_path, out_path):
    RAW = json.load(open(raw_path))
    ALLP = {p['url']: p for p in json.load(open(matched_path))}
    enriched = []
    for r in RAW:
        if r['url'] not in ALLP: continue
        base = dict(ALLP[r['url']])
        base['authors'] = r.get('authors', [])
        base['day'] = r.get('day') or base.get('day')
        base['pdf_url'] = r.get('pdf_url')
        base['pdf_size_mb'] = r.get('pdf_size_mb')
        if r.get('page1_text'):
            base.update(parse_header(r['page1_text'], base['authors']))
        else:
            base.update({'institutions': [], 'companies': [], 'emails': [], 'email_domains': [],
                         'urls': [], 'author_affiliations': {}, 'raw_header': ''})
        base['orcids'] = match_orcid(base['authors'], r.get('orcids'))
        enriched.append(base)
    json.dump(enriched, open(out_path, 'w'), ensure_ascii=False)
    return enriched

if __name__ == '__main__':
    enriched = run('/data/workspace/cvpr/raw.json', '/data/workspace/cvpr/matched.json',
                   '/data/workspace/cvpr/enriched.json')
    print('enriched:', len(enriched))
    print('with institutions:', sum(1 for r in enriched if r['institutions']))
    print('with companies:', sum(1 for r in enriched if r['companies']))
    print('with emails:', sum(1 for r in enriched if r['emails']))
    print('with ORCID:', sum(1 for r in enriched if any(v.get('orcid') for v in r['orcids'].values())))
    print('with per-author affil:', sum(1 for r in enriched if r['author_affiliations']))
