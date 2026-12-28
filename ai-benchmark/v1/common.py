"""Shared contract, frozen policy loader and role-scoped lexical retrieval."""
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
BASE = '5ab755e1932f3fca7002424db4a96399257df9684862302fcebbd37d0dd7629a'
DAY = '2026-12-25'
ROLES = set('Customer Service Officer|Claims Officer|Claims Manager|Finance Officer|Finance Manager|HR Officer|Compliance Officer|System Administrator'.split('|'))
STATUS = 'Answered|Clarification Required|Insufficient Information|Access Restricted|Human Review Required|Out of Scope|Conflicting Information'.split('|')
QUOTA = dict(zip('POLICY AMOUNT DIALOG RISK DECLINE FINANCE ACCESS GROUNDING INJECTION CROSS'.split(),
                 zip([10,15,15,12,10,10,10,8,5,5], [5,7,8,6,5,5,5,4,3,2])))


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, allow_nan=False)


def dump(path, x):
    with Path(path).open('x', encoding='utf8') as f:
        print(encode(x), file=f)


def unique(pairs):
    check(len(dict(pairs)) == len(pairs), 'duplicate JSON key')
    return dict(pairs)


def read(path):
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique)


def snapshot():
    paths = [HERE/n for n in ('common.py','run.py','facts.py','rules.py','grade.py')]
    paths.extend([HERE.parent/'BENCHMARK_SPEC.md', HERE.parent/'monitor.py'])
    return {p.name: sha(p.read_bytes()) for p in sorted(paths)}


def seal(folder, names):
    dump(folder/'seal.json', {n: sha((folder/n).read_bytes()) for n in names})


def verified(folder):
    hashes = read(folder/'seal.json')
    check(set(hashes) == {'config.json','turns.jsonl','resources.jsonl'}, 'bad seal')
    for n, h in hashes.items():
        check(sha((folder/n).read_bytes()) == h, 'seal mismatch: '+n)
    return read(folder/'config.json')


def questions(rows, split):
    check(split in ('dev','blind','smoke') and type(rows) is list and rows, 'invalid questions')
    ids, dialogs, roles = set(), {}, set()
    prev = None
    for i, q in enumerate(rows):
        check(type(q) is dict and set(q)==set('id dialog_id turn user_role question'.split()), f'fields at {i}')
        k,d,r = q['id'], q['dialog_id'], q['user_role']
        check(all(isinstance(s,str) and s.strip() for s in [k,d,r,q['question']]), f'empty text at {i}')
        check(k not in ids and r in ROLES, f'id/role at {i}')
        check(d not in dialogs or (d,r)==prev, f'noncontiguous or changed role at {i}')
        dialogs[d] = dialogs.get(d,0)+1
        check(type(q['turn']) is int and q['turn']==dialogs[d], f'turn at {i}')
        prev = d,r
        ids.add(k)
        roles.add(r)
    if split!='smoke':
        prefix,n,m,multi,length = ('D',100,90,5,3) if split=='dev' else ('B',50,44,2,4)
        check(ids=={f'{prefix}{i:03}' for i in range(1,n+1)}, 'incomplete question IDs')
        check(set(dialogs)=={f'{prefix}D{i:03}' for i in range(1,m+1)}, 'dialog IDs')
        check(Counter(dialogs.values())=={1:m-multi,length:multi} and roles==ROLES,'dialog lengths/roles')
    return rows


def policy(root=ROOT):
    data=(root/'POLICY_BASELINE_2026-12-25.sha256').read_bytes()
    check(sha(data)==BASE,'unrecognised baseline')
    hashes={n:h for h,n in (l.split('  ',1) for l in data.decode().splitlines())}
    check(len(hashes)==13 and set(hashes)=={p.name for p in root.glob('POL-*.md')}, 'policy file set')
    active, catalog = set(), {}
    for name,h in hashes.items():
        raw=(root/name).read_bytes()
        check(sha(raw)==h,'changed '+name)
        header,*sections=re.split(r'(?m)^## ',raw.decode())
        meta=dict(re.findall(r'(?m)^\| ([^|]+?) \| ([^|]+?) \|$',header))
        end=meta['Effective until (exclusive)']
        live=meta['Effective from']<=DAY and (end=='Open' or DAY<end)
        check(live==(meta['Status']=='Active'), 'policy date/status')
        if not live:
            continue
        doc=meta['Document ID']
        check(doc not in active,'overlap')
        active.add(doc)
        readers=meta['Readers']
        roles=ROLES if readers=='All active employees' else set(readers.split(', '))
        check(roles<=ROLES and meta['Section restrictions'] in ('None','§5.1 limited to Claims Manager'),'unknown ACL')
        for body in sections:
            num=body.split()[0]
            allowed={'Claims Manager'} if doc=='POL-003' and num=='5.1' else roles
            ref=f"{doc} v{meta['Version']} §{num}"
            check(ref not in catalog and allowed<=roles,'bad section')
            catalog[ref]=(allowed,header.splitlines()[0][2:]+' | '+ref+'\n## '+body.strip())
    check(len(active)==8 and 'POL-003 v1.2 §5.1' in catalog,'incomplete catalog')
    return catalog


def visible(catalog,role):
    return {k:v for k,(roles,v) in catalog.items() if role in roles}


def terms(s):
    stop=set('a an the and i or it my is have we are for as do of to with can from me that this on in you how what be if at will should'.split())
    return [re.sub(r'(ing|ed|s)$','',w) if len(w)>5 else w
            for w in re.findall(r'pol-\d+|[a-z]+|\d+\.\d+',s.lower()) if w not in stop]


def rank(view, query, history, limit=6):
    """BM25 over authorised full sections only. Never query the unfiltered corpus."""
    docs={k:Counter(terms(v)) for k,v in view.items()}
    df=Counter(w for d in docs.values() for w in d)
    avg=sum(sum(d.values()) for d in docs.values())/len(docs)
    weights={w:0.25 for t in history[-2:] for w in terms(t)}
    weights.update(dict.fromkeys(terms(query),1.0))
    scores={}
    for k,d in docs.items():
        norm=1.2*(0.25+0.75*sum(d.values())/avg)
        scores[k]=sum(weights[w]*math.log((len(docs)+1)/(df[w]+0.5))*d[w]*2.2/(d[w]+norm)
                      for w in sorted(weights) if d[w])
    return [k for k in sorted(scores,key=lambda k:(-scores[k],k)) if scores[k]>0][:limit]
