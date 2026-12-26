"""Control independiente de etiquetas, trazas, empates y revocación. Ejecutar sin -O."""
from pathlib import Path
from collections import Counter
import csv
import sys
import json
import statistics
import math
from experimento import Doc, Persona, Indice, permite, alcance, replace


def leer(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def oraculo(r):
    """Genera los IDs permitidos a partir de la matriz declarada. No llama a permite()."""
    e = r['empresa']
    resultado = {f'PUB-{t}' for t in range(1, 7)} | {f'{e}-INT-{t}' for t in range(1, 7)}
    perfiles = {'soporte': 'O', 'gestor': 'OE', 'otro_gestor': 'OE', 'supervision': 'OE', 'otra_filial': 'OE'}
    cartera = [f'{e}{j:02}' for j in range(1, 9)] if r['perfil'] == 'supervision' else [r['cartera']]
    for contrato in cartera:
        for clase in perfiles[r['perfil']]:
            resultado.update((f'{contrato}-{clase}{t}' for t in range(1, 7)))
    return resultado


def auditar(base):
    if not __debug__:
        raise RuntimeError('No ejecute en modo -O.')
    docs = [
        Doc(
            r['id'],
            r['empresa'],
            r['contrato'],
            r['clase'],
            r['tema'],
            r['texto'],
            r['vigente'] == 'True',
        )
        for r in leer(base / 'corpus.csv')
    ]
    idx = Indice(docs)
    ids = [d.id for d in docs]
    assert len(set(ids)) == len(ids) == 414
    casos = leer(base / 'casos.csv')
    trazas = leer(base / 'trazas.csv')
    assert len(casos) == 5760 and len(trazas) == 3 * len(casos)
    cuenta = Counter()
    for i, c in enumerate(casos):
        a = oraculo(c)
        p = Persona(c['empresa'], c['rol'], tuple(c['cartera'].split()))
        assert a == {ids[z] for z in alcance(p, docs)}
        assert len(a) == int(c['alcance'])
        obj = c['objetivo']
        ok = obj in a
        assert ok == bool(int(c['autorizado']))
        t = trazas[3 * i:3 * i + 3]
        assert [x['metodo'] for x in t] == ['libre', 'posterior', 'previa']
        for fila in t:
            assert fila['caso'] == c['caso'] and fila['objetivo'] == obj
            cand = fila['candidatos'].split()
            ctx = fila['contexto'].split()
            assert len(ctx) == int(fila['n_contexto']) and len(cand) == int(fila['n_candidatos'])
            assert len(set(cand)) == len(cand)
            assert int(fila['indebidos_candidatos']) == len(set(cand) - a)
            assert int(fila['indebidos_contexto']) == len(set(ctx) - a)
            assert (ok and obj in ctx) == bool(int(fila['acierto']))
            assert (not ok and obj in ctx) == bool(int(fila['objetivo_prohibido']))
            if fila['metodo'] != 'libre':
                assert not set(ctx) - a
        assert t[1]['candidatos'] == t[0]['candidatos']
        assert t[1]['contexto'].split() == [x for x in t[0]['candidatos'].split() if x in a]
        assert set(t[1]['contexto'].split()) <= set(t[2]['contexto'].split())
        if not ok:
            continue
        x = idx.vector(c['pregunta'])
        # Cota independiente del orden con el que se desempatan las puntuaciones iguales.
        scores = [sum((v * y.get(w, 0.0) for (w, v) in x.items())) for y in idx.vec]
        s = scores[ids.index(obj)]
        for nombre, permitidos in [('posterior', None), ('previa', a)]:
            rank = [v for (did, v) in zip(ids, scores) if permitidos is None or did in permitidos]
            minimo = 1 + sum((v > s for v in rank))
            maximo = sum((v >= s for v in rank))
            cuenta[nombre + '_seguro'] += int(s > 0 and maximo <= 5)
            cuenta[nombre + '_posible'] += int(s > 0 and minimo <= 5)
        ant = int(t[1]['acierto'])
        pre = int(t[2]['acierto'])
        cuenta['ganancias'] += int(ant < pre)
        cuenta['perdidas'] += int(ant > pre)
        if not pre:
            cuenta['fallos_' + c['perfil'] + '_' + obj[-2:]] += 1
    assert cuenta['ganancias'] == 424 and cuenta['perdidas'] == 0
    persona = Persona('A', 'gestor', ('A01',))
    d = next((x for x in docs if x.id == 'A01-E1'))
    negativas = [
        (None, d),
        (replace(persona, activa=False), d),
        (replace(persona, rol='desconocido'), d),
        (replace(persona, finalidad='otra'), d),
        (replace(persona, empresa=''), d),
        (replace(persona, cartera=()), d),
        (replace(persona, rol='soporte'), d),
        (persona, replace(d, clase='')),
        (persona, replace(d, vigente=False)),
        (persona, replace(d, empresa='B')),
        (persona, replace(d, contrato='*')),
    ]
    assert permite(persona, d)
    assert all((not permite(p, o) for (p, o) in negativas))
    assert [int(r['indebidos_ctx']) for r in leer(base / 'revocacion.csv')] == [0, 3, 0, 0]
    if (base / 'mediciones.csv').exists():
        muestras = leer(base / 'mediciones.csv')
        for r in leer(base / 'tiempos.csv'):
            ms = [int(t['ns']) / 1000000.0 for t in muestras if t['metodo'] == r['metodo']]
            assert int(r['n']) == len(ms) == 17280
            assert round(statistics.median(ms), 6) == float(r['mediana_ms'])
            assert round(sorted(ms)[math.ceil(len(ms) * 0.95) - 1], 6) == float(r['p95_ms'])
    info = dict(
        decisiones_contrastadas=len(casos) * len(docs),
        trazas=len(trazas),
        pruebas_negativas=len(negativas),
        **cuenta,
    )
    (base / 'auditoria.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    print(json.dumps(info, indent=2))


if __name__ == '__main__':
    auditar(Path(sys.argv[1]) if len(sys.argv) > 1 else Path('resultados'))
