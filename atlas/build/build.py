#!/usr/bin/env python3
"""Build the document map: atlas/data/*.json + atlas/samples/* -> one self-contained atlas/index.html.

    python3 atlas/build/build.py                       # public map
    python3 atlas/build/build.py --check               # only validate the data
    python3 atlas/build/build.py --own my.json --out map.html   # your private copy with your own progress

my.json (never commit it): {"own": {"<document id>": {"s": "found|nothing|wait|todo|na", "t": {"ru": "", "en": ""}}},
                            "next": [{"d": "<document id>", "t": {"ru": "", "en": ""}}]}
"""
import argparse, base64, json, pathlib, sys
B = pathlib.Path(__file__).resolve().parent; A = B.parent
ACC, STATES = {'free', 'paid', 'ask', 'kin', 'portal', 'closed', 'home'}, {'found', 'nothing', 'wait', 'todo', 'na'}

def load():
    r = lambda n: json.loads((A / 'data' / n).read_text(encoding='utf-8'))
    return r('groups.json'), r('documents.json'), r('places.json')

def check(g, docs, places):
    bad = []; groups = {x['id'] for c in g['clusters'] for x in c['groups']}; pg = {x['id'] for x in g['place_groups']}; pid = {p['id'] for p in places}
    two = lambda o, k, i: bad.append(f'{i}: "{k}" needs both "ru" and "en"') if not (isinstance(o.get(k), dict) and o[k].get('ru') and o[k].get('en')) else None
    seen = set()
    for d in docs:
        i = d.get('id', '?')
        if i in seen: bad.append(f'{i}: the id is used twice')
        seen.add(i)
        for k in ('name', 'what', 'tip'): two(d, k, i)
        if d.get('group') not in groups: bad.append(f'{i}: unknown group {d.get("group")}')
        if d.get('access') not in ACC: bad.append(f'{i}: unknown access {d.get("access")}')
        if not (isinstance(d.get('from'), int) and isinstance(d.get('to'), int) and 1400 < d['from'] <= d['to'] <= 2026): bad.append(f'{i}: check "from" and "to"')
        if not d.get('places'): bad.append(f'{i}: name at least one place')
        bad += [f'{i}: unknown place {p}' for p in d.get('places', []) if p not in pid] + [f'{i}: unknown country {c}' for c in d.get('countries', []) if c not in g['countries']]
        s = d.get('sample')
        if s and not ((A / 'samples' / s['file']).exists() and s.get('page') and s.get('license')): bad.append(f'{i}: a sample needs a file, a page and a license')
    for c in g['clusters']:
        for x in c['groups']:
            n = sum(d.get('group') == x['id'] for d in docs)
            if not 1 <= n <= 8: bad.append(f'group {x["id"]}: {n} documents, split or merge it (1-8)')
    for p in places:
        for k in ('name', 'what', 'how'): two(p, k, p['id'])
        if p['group'] not in pg: bad.append(f'{p["id"]}: unknown place group')
        if not any(p['id'] in d.get('places', []) for d in docs): bad.append(f'{p["id"]}: no document points here')
    return bad

def main():
    a = argparse.ArgumentParser(); a.add_argument('--check', action='store_true'); a.add_argument('--own'); a.add_argument('--out', default=str(A / 'index.html')); a.add_argument('--lang', default=''); a.add_argument('--crumb', default=''); a.add_argument('--title', default='Every document a family leaves'); o = a.parse_args()
    g, docs, places = load(); bad = check(g, docs, places)
    if bad: print('\n'.join(bad)); sys.exit(1)
    print(f'OK: {len(docs)} document types, {len(places)} places, {sum(bool(d.get("sample")) for d in docs)} samples')
    if o.check: return
    own = json.loads(pathlib.Path(o.own).read_text(encoding='utf-8')) if o.own else {}
    ids = {d['id'] for d in docs}; wrong = [k for k, v in own.get('own', {}).items() if k not in ids or v['s'] not in STATES] + [n['d'] for n in own.get('next', []) if n['d'] not in ids]
    if wrong: sys.exit(f'unknown ids or states in {o.own}: {wrong}')
    def sample(d):
        s = d.get('sample')
        return s and dict(src='data:image/webp;base64,' + base64.b64encode((A / 'samples' / s['file']).read_bytes()).decode(), page=s['page'], lic=s['license'], by=s.get('by', ''))
    data = dict(lang=o.lang, countries=g['countries'], access=g['access'], events=g['events'],
        clusters=[dict(id=c['id'], n=c['name'], groups=[dict(id=x['id'], n=x['name']) for x in c['groups']]) for c in g['clusters']], pgroups=[dict(id=x['id'], n=x['name']) for x in g['place_groups']],
        docs=[{k: v for k, v in dict(id=d['id'], g=d['group'], a=d['from'], b=d['to'], cc=d['countries'], acc=d['access'], ph=int(bool(d.get('photo'))), pl=d['places'], n=d['name'], w=d['what'], t=d['tip'], im=sample(d), own=own.get('own', {}).get(d['id'])).items() if v is not None} for d in docs],
        places=[dict(id=p['id'], g=p['group'], n=p['name'], w=p['what'], t=p['how'], links=p.get('links', [])) for p in places])
    if own: data |= dict(own=1, next=own.get('next', []))
    h = (B / 'shell.html').read_text(encoding='utf-8')
    for k, v in dict(TITLE=o.title, H1=o.title, CRUMB=o.crumb, SUGGEST='https://github.com/kravtsovd/agentic-genealogy/issues/new?template=document-type.yml', CSS=(B / 'atlas.css').read_text(encoding='utf-8'), JS=(B / 'atlas.js').read_text(encoding='utf-8'), DATA=json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')).items(): h = h.replace(f'%%{k}%%', v)
    pathlib.Path(o.out).write_text(h, encoding='utf-8'); print(o.out, round(len(h.encode()) / 1e6, 2), 'MB')
main()
