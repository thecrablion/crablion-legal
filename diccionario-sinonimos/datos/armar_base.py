# Arma las dos bases de la app, una por fuente y cada una con su licencia:
#   openthesaurus.tsv.gz  ← OpenThesaurus en español (LGPL 2.1)
#   wikcionario.tsv.gz    ← sinónimos y antónimos de Wikcionario en español (CC BY-SA 4.0)
# La app junta las dos al mostrar una palabra. Uso: python armar_base.py <carpeta con th_es_v2.dat y wikt.jsonl.gz> <carpeta de salida>
import gzip, json, re, sys, collections
sys.stdout.reconfigure(encoding='utf-8')
D, OUT = sys.argv[1], sys.argv[2]
GROSERIAS = set('''pendejo pendeja cabrón cabrona chingar chingado chingada chingón puto puta verga pinche mamada culero culera
joto maricón marica mierda coño carajo culo follar polla puñeta pajero pajera zorra perra güey buey ojete mamón mamona
cojones cojón orto celulitis huevón huevona gilipollas hostia joder jodido jodida panocha pito chocha concha teta tetas nalga'''.split())
MAL = {'vulg.', 'vulgar', 'malsonante', 'despectivo', 'peyorativo', 'obsceno', 'insulto', 'ofensivo', 'malsonante.'}
ok = re.compile(r"^[a-záéíóúüñ][a-záéíóúüñ' -]{0,38}$")
def limpia(w):
    w = re.sub(r'\([^)]*\)', '', w).strip().lower()
    return w if ok.match(w) and w not in GROSERIAS and not any(g in w.split() for g in GROSERIAS) else None

def nueva():
    return collections.defaultdict(list), collections.defaultdict(set)   # palabra -> grupos; palabra -> antónimos
syn, ant = nueva()
# 1) OpenThesaurus
L = open(f'{D}/th_es_v2.dat', encoding='latin-1').read().splitlines(); i = 1
while i < len(L):
    w, n = L[i].rsplit('|', 1); n = int(n); senses = L[i+1:i+1+n]; i += 1 + n
    w = limpia(w)
    if not w: continue
    for s in senses:
        partes = s.split('|')[1:]
        g = []
        for p in partes:
            tags = set(re.findall(r'\(([^)]*)\)', p))
            if tags & MAL: continue
            x = limpia(p)
            if not x or x == w: continue
            if 'Antónimo' in tags: ant[w].add(x)
            else: g.append(x)
        if g: syn[w].append(g)
bases = {'openthesaurus': (syn, ant)}
syn, ant = nueva()
# 2) Wikcionario
with gzip.open(f'{D}/wikt.jsonl.gz', 'rt', encoding='utf-8') as f:
    for line in f:
        if '"lang_code": "es"' not in line: continue
        o = json.loads(line)
        if o.get('lang_code') != 'es': continue
        w = limpia(o.get('word', ''))
        if not w: continue
        todos = list(o.get('synonyms') or []) + [dict(x, sense_index=str(k)) for k, se in enumerate(o.get('senses', []), 1) for x in se.get('synonyms', [])]
        grupos = collections.defaultdict(list)
        for x in todos:
            tags = set(x.get('tags') or []) | set(x.get('raw_tags') or [])
            if {t.lower() for t in tags} & MAL: continue
            y = limpia(x.get('word', ''))
            if y and y != w: grupos[(o.get('pos'), x.get('sense_index', '0'))].append(y)
        for g in grupos.values(): syn[w].append(g)
        for x in list(o.get('antonyms') or []) + [x for se in o.get('senses', []) for x in se.get('antonyms', [])]:
            y = limpia(x.get('word', ''))
            if y and y != w: ant[w].add(y)
bases['wikcionario'] = (syn, ant)

# 3) y 4) por cada fuente: quitar repetidos y agregar las entradas al revés
def escribir(nombre, syn, ant):
    # 3) Deduplicar: sin repetidos dentro del grupo; quitar grupos contenidos en otro
    fin = {}
    for w in set(syn) | set(ant):
        gs = []
        for g in syn.get(w, []):
            g = list(dict.fromkeys(g))
            gs.append(g)
        gs.sort(key=len, reverse=True)
        keep = []
        for g in gs:
            if not any(set(g) <= set(k) for k in keep): keep.append(g)
        a = sorted(ant.get(w, set()) - {x for g in keep for x in g})
        if keep or a: fin[w] = (keep, a)
    # 4) Palabras que solo aparecen dentro de la lista de otra: se buscan al revés (hasta 6 grupos), marcadas con «~»
    inv = collections.defaultdict(list)
    for w, (keep, a) in fin.items():
        for g in keep:
            for x in g:
                if x not in fin and ' ' not in x: inv[x].append([w] + [y for y in g if y != x])
    for x, gs in inv.items():
        fin['~' + x] = (gs[:6], [])
    with gzip.open(f'{OUT}/{nombre}.tsv.gz', 'wt', encoding='utf-8', newline='\n', compresslevel=9) as out:
        for w in sorted(fin):
            keep, a = fin[w]
            out.write(w + '\t' + '|'.join(','.join(g) for g in keep) + '\t' + ','.join(a) + '\n')
    print(nombre, 'directas', sum(1 for k in fin if not k.startswith('~')), 'inversas', sum(1 for k in fin if k.startswith('~')), 'con antónimos', sum(1 for v in fin.values() if v[1]))

for nombre, (sy, an) in bases.items():
    escribir(nombre, sy, an)
