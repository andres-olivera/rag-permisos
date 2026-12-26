"""Genera un visor con las trazas de una réplica y contrasta sus totales."""
import argparse
import json
from pathlib import Path
from auditoria import oraculo, leer
import experimento as e

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument('directorio', nargs='?', type=Path, default=Path('resultados'))
ap.add_argument('--salida', type=Path, default=Path('visor.html'))
args = ap.parse_args()
R = args.directorio

docs = e.corpus()
ids = [d.id for d in docs]
pos = {v: k for (k, v) in enumerate(ids)}
assert ids == [r['id'] for r in leer(R / 'corpus.csv')]
textos = [d.texto for d in docs]
indice = e.Indice(docs)
casos = leer(R / 'casos.csv')
trazas = leer(R / 'trazas.csv')
sens = leer(R / 'sensibilidad.csv')
qmap = {}
qs = []
ranks = []
pmap = {}
ps = []
data = []
objetivos = list(dict.fromkeys((r['objetivo'] for r in casos)))
aux = {l: [0, 0, 0] for l in e.TRAMOS}
for j, r in enumerate(casos):
    pregunta = r['pregunta']
    if pregunta not in qmap:
        qmap[pregunta] = len(qs)
        qs.append(pregunta)
        ranks.append(indice.orden(indice.vector(pregunta), indice.todos))
    q = qmap[pregunta]
    alcance = sorted(map(pos.get, oraculo(r)))
    key = (r['empresa'], r['rol'], r['cartera'], tuple(alcance))
    if key not in pmap:
        pmap[key] = len(ps)
        ps.append(key)
    p = pmap[key]
    data.append((q, p))
    assert int(r['caso']) == j + 1 and r['objetivo'] == objetivos[j // 15]
    assert r['perfil'] == e.PERFILES[j % 5] and r['variante'] == ['codigo', 'alias', 'parafrasis'][j // 5 % 3]
    vis = set(alcance)
    g = ranks[q]
    scoped = [z for z in g if z in vis]
    global5 = g[:5]
    post5 = [z for z in global5 if z in vis]
    for a, b in zip(trazas[3 * j:3 * j + 3], [global5, post5, scoped[:5]]):
        assert a['contexto'].split() == [ids[z] for z in b]
    for l in aux:
        cand = g[:l]
        filtered = [z for z in cand if z in vis]
        aux[l][0] += int(pos[r['objetivo']] in filtered[:5])
        aux[l][1] += len(cand)
        aux[l][2] += len(cand) - len(filtered)
for row in sens:
    assert [int(row[k]) for k in ('aciertos', 'candidatos', 'indebidos_cand')] == aux[int(row['L'])]
assert len(qs) == 576
out = dict(
    ids=ids,
    textos=textos,
    casos=data,
    objetivos=list(map(pos.get, objetivos)),
    preguntas=qs,
    perfiles=ps,
    orden=ranks,
    sens=sens,
)
source = Path(__file__).with_name('plantilla.txt').read_text(encoding='utf-8')
html = source.replace('@@DATA@@', json.dumps(out, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'))
args.salida.write_text(html, encoding='utf-8')
print(
    'Verificados',
    len(data),
    'casos,',
    len(trazas),
    'trazas y',
    len(data) * len(sens),
    'combinaciones de límite y perfil',
)
