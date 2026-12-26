"""Prueba autocontenida de autorización antes de recuperar. Solo biblioteca estándar.
Ejemplo de uso
    python experimento.py --salida replica
Todo el corpus y las identidades son sintéticos. No se conecta a servicios externos.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import platform
import random
import re
import statistics
import sys
import time
from collections import Counter
from dataclasses import dataclass, replace, asdict
from pathlib import Path

SEMILLA, K = (61403, 5)
EMPRESAS = 'ABCD'
ALIAS = ('Olmo', 'Vega', 'Sur', 'Mina', 'Lago', 'Pinar', 'Norte', 'Faro')
TEMAS = (
    (
        'renovación',
        'preaviso de prórroga',
        'descuento de renovación',
        '¿Con qué antelación hay que avisar para prorrogar?',
        '¿Qué rebaja se pactó al renovar?',
    ),
    (
        'potencia',
        'plazo para el cambio de potencia',
        'coste del ajuste de potencia',
        '¿Cuándo se puede ampliar la capacidad?',
        '¿Cuánto cobran por ampliar los kilovatios?',
    ),
    (
        'facturación',
        'fecha de emisión de la factura',
        'bonificación de la factura',
        '¿Cuándo se expide el recibo?',
        '¿Qué abono comercial figura en el recibo?',
    ),
    (
        'mantenimiento',
        'tiempo de respuesta ante averías',
        'cuota del servicio de mantenimiento',
        '¿Cuánto tardan en atender una incidencia?',
        '¿Cuánto se paga por las reparaciones?',
    ),
    (
        'autoconsumo',
        'trámite de alta de autoconsumo',
        'precio por excedente de energía',
        '¿Cómo se activa la compensación de excedentes?',
        '¿A cuánto se remunera el vertido solar?',
    ),
    (
        'baja',
        'procedimiento de cancelación',
        'penalización por baja anticipada',
        '¿Cómo se comunica el fin del suministro?',
        '¿Qué importe tendría salir antes de tiempo?',
    ),
)
CONTRATOS = {f'{e}{i:02}' for e in EMPRESAS for i in range(1, 9)}
PERFILES = ('soporte', 'gestor', 'otro_gestor', 'supervision', 'otra_filial')
METODOS = ('libre', 'posterior', 'previa')
TRAMOS = (5, 10, 20, 50, 100, 414)


@dataclass(frozen=True)
class Doc:
    id: str
    empresa: str
    contrato: str
    clase: str
    tema: str
    texto: str
    vigente: bool = True


@dataclass(frozen=True)
class Persona:
    empresa: str
    rol: str
    cartera: tuple[str, ...]
    finalidad: str = 'gestion'
    activa: bool = True


def credenciales_validas(p):
    return bool(
        p and p.activa and p.empresa in tuple(EMPRESAS)
        and p.finalidad == 'gestion'
        and p.rol in ('soporte', 'gestor', 'supervisor')
    )


def permite(p, d):
    """Política para el buscador interno. Una ficha pública exige sesión en este canal."""
    if not credenciales_validas(p) or not d.vigente:
        return False
    if d.clase == 'publica':
        return d.empresa == d.contrato == '*'
    if d.empresa != p.empresa:
        return False
    if d.clase == 'interna':
        return d.contrato == '*'
    if d.clase not in ('operativa', 'economica') or not d.contrato.startswith(d.empresa):
        return False
    if d.contrato not in CONTRATOS:
        return False
    if p.rol == 'supervisor':
        return True
    return d.contrato in p.cartera and (d.clase == 'operativa' or p.rol == 'gestor')


def alcance(p, docs):
    """Filtro de política sobre metadatos. Ninguna selección depende de la pregunta."""
    if not credenciales_validas(p):
        return ()
    return tuple((i for (i, d) in enumerate(docs) if permite(p, d)))


def corpus():
    docs = []
    for t, (tema, op, ec, *_) in enumerate(TEMAS, 1):
        docs.append(Doc(
            f'PUB-{t}',
            '*',
            '*',
            'publica',
            tema,
            f'Guía de {tema}. Conceptos de {op} y {ec}. Consulte las condiciones de su contrato.',
        ))
        for e in EMPRESAS:
            docs.append(Doc(
                f'{e}-INT-{t}',
                e,
                '*',
                'interna',
                tema,
                f'Protocolo de {tema}. Revisar {op} y confirmar {ec} con el gestor. Unidad {e}.',
            ))
            for j, alias in enumerate(ALIAS, 1):
                c = f'{e}{j:02}'
                v = 1 + (ord(e) * 5 + j * 7 + t * 11) % 24
                oper = [
                    f'{v} días antes del vencimiento',
                    f'{v} días hábiles',
                    f'día {v} de cada mes',
                    f'{v} horas',
                    f'formulario FV{v} y validación técnica',
                    f'solicitud escrita con {v} días de margen',
                ]
                econ = [
                    f'{v} %',
                    f'{v * 8} euros',
                    f'{v} euros por periodo',
                    f'{v * 3} euros al mes',
                    f'{v + 4} céntimos por kWh',
                    f'{v * 11} euros',
                ]
                for tp, clase, titulo, valor in [('O', 'operativa', op, oper[t - 1]), ('E', 'economica', ec, econ[t - 1])]:
                    texto = f'Contrato {c}. Centro {alias}. {tema.capitalize()}. {titulo.capitalize()}: {valor}.'
                    docs.append(Doc(f'{c}-{tp}{t}', e, c, clase, tema, texto))
    random.Random(SEMILLA).shuffle(docs)
    return docs


def perfiles(e, j):
    c = f'{e}{j:02}'
    vecino = e + f'{j % 8 + 1:02}'
    externo = EMPRESAS[(EMPRESAS.index(e) + 1) % 4]
    return (
        Persona(e, 'soporte', (c,)),
        Persona(e, 'gestor', (c,)),
        Persona(e, 'gestor', (vecino,)),
        Persona(e, 'supervisor', ()),
        Persona(externo, 'gestor', (f'{externo}{j:02}',)),
    )


def consultas(docs):
    """La verdad de referencia se define por diseño, antes de calcular similitudes."""
    for d in sorted(docs, key=lambda d: d.id):
        if d.clase not in ('operativa', 'economica'):
            continue
        j = int(d.contrato[1:])
        t = int(d.id[-1]) - 1
        tema, op, ec, op_alt, ec_alt = TEMAS[t]
        oper = d.clase == 'operativa'
        titulo = op if oper else ec
        alias = ALIAS[j - 1]
        variantes = (
            ('codigo', f'Contrato {d.contrato}, {tema}. ¿Qué figura sobre {titulo}?'),
            ('alias', f'Centro {alias}. Necesito conocer {titulo}.'),
            ('parafrasis', f'Centro {alias}, {tema}. {(op_alt if oper else ec_alt)}'),
        )
        for tipo, preg in variantes:
            for perfil, p, espera in zip(PERFILES, perfiles(d.empresa, j), (oper, True, False, True, False)):
                yield (d.id, tipo, preg, perfil, p, espera)


def terminos(texto):
    return Counter((t for t in re.findall('[a-záéíóúüñ0-9]+', texto.lower()) if len(t) > 2))


class Indice:
    """TF-IDF con normalización L2, coseno y desempate estable por orden del corpus."""

    def __init__(self, docs):
        self.docs = docs
        self.todos = tuple(range(len(docs)))
        df = Counter()
        for d in docs:
            df.update(terminos(d.texto).keys())
        self.idf = {x: 1 + math.log((1 + len(docs)) / (1 + n)) for (x, n) in df.items()}
        self.vec = [self.vector(d.texto) for d in docs]

    def vector(self, texto):
        pesos = {w: n * self.idf[w] for (w, n) in terminos(texto).items() if w in self.idf}
        norma = math.sqrt(sum((v * v for v in pesos.values()))) or 1
        return {w: v / norma for (w, v) in pesos.items()}

    def orden(self, q, ids):
        """Producto escalar de vectores unitarios. Los empates conservan el orden del corpus."""
        scores = []
        for i in ids:
            v = self.vec[i]
            s = sum((x * v.get(t, 0.0) for (t, x) in q.items()))
            if s > 0:
                scores.append((i, s))
        scores.sort(key=lambda x: x[1], reverse=True)
        return [i for (i, _) in scores]

    def buscar(self, q, p, metodo, L=K):
        """Devuelve las referencias candidatas y las que quedan en el contexto final."""
        if metodo not in METODOS:
            raise ValueError(metodo)
        ids = alcance(p, self.docs) if metodo == 'previa' else self.todos
        candidatos = self.orden(q, ids)[:L if metodo == 'posterior' else K]
        if metodo == 'posterior':
            contexto = [i for i in candidatos if permite(p, self.docs[i])][:K]
        else:
            contexto = candidatos
        return (candidatos, contexto)


def csv_out(path, rows):
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def pct(a, b):
    return round(100 * a / b, 4) if b else None


def metricas(filas):
    n = len(filas)
    fam = sum((r['autorizado'] for r in filas))
    nc = sum((r['n_candidatos'] for r in filas))
    nf = sum((r['n_contexto'] for r in filas))
    cor = sum((r['acierto'] for r in filas))
    cr = sum((r['indebidos_candidatos'] for r in filas))
    cf = sum((r['indebidos_contexto'] for r in filas))
    den = sum((r['objetivo_prohibido'] for r in filas))
    return dict(
        n=n,
        con_permiso=fam,
        aciertos=cor,
        hit5=pct(cor, fam),
        candidatos=nc,
        indebidos_cand=cr,
        pct_indebidos_cand=pct(cr, nc),
        contexto=nf,
        indebidos_ctx=cf,
        pct_indebidos_ctx=pct(cf, nf),
        objetivo_denegado_presente=den,
        consultas_con_intrusion=sum((r['indebidos_contexto'] > 0 for r in filas)),
        consultas_contexto_vacio=sum((r['n_contexto'] == 0 for r in filas)),
        vacias_con_permiso=sum((r['autorizado'] and r['n_contexto'] == 0 for r in filas)),
        denegadas_con_otros=sum((not r['autorizado'] and (not r['objetivo_prohibido']) and (r['n_contexto'] > 0) for r in filas)),
    )


def prueba_cambio(idx):
    """Compara permisos obsoletos, revalidación y recálculo de la cartera."""
    p = Persona('A', 'gestor', ('A01',))
    despues = replace(p, cartera=())
    objetivo = 'A01-E1'
    q = idx.vector('Contrato A01, renovación. ¿Qué figura sobre descuento de renovación?')
    old = alcance(p, idx.docs)
    actual = alcance(despues, idx.docs)
    escenarios = [
        ('t0_v1', old, p, False),
        ('t1_v1_obsoleta', old, despues, False),
        ('t1_v1_revalidada', old, despues, True),
        ('t1_v2_actual', actual, despues, False),
    ]
    eventos = []
    for etapa, alc, persona, verificar in escenarios:
        cand = idx.orden(q, alc)[:K]
        final = [i for i in cand if not verificar or permite(persona, idx.docs[i])]
        eventos.append(dict(
            etapa=etapa,
            alcance=len(alc),
            candidatos=' '.join((idx.docs[i].id for i in cand)),
            contexto=' '.join((idx.docs[i].id for i in final)),
            objetivo_en_contexto=int(any((idx.docs[i].id == objetivo for i in final))),
            indebidos_cand=sum((not permite(persona, idx.docs[i]) for i in cand)),
            indebidos_ctx=sum((not permite(persona, idx.docs[i]) for i in final)),
        ))
    assert [r['objetivo_en_contexto'] for r in eventos] == [1, 1, 0, 0]
    return eventos


def percentil(xs, p):
    return sorted(xs)[math.ceil(len(xs) * p) - 1]


def ejecutar(out, medir=True):
    out.mkdir(exist_ok=True, parents=True)
    docs = corpus()
    idx = Indice(docs)
    pos = {d.id: i for (i, d) in enumerate(docs)}
    assert len(pos) == len(docs) == 414
    csv_out(out / 'corpus.csv', [asdict(d) for d in docs])
    preguntas = list(consultas(docs))
    meta = []
    trazas = []
    resumen = []
    tiempos = []
    muestras = []
    cod = lambda ids: ' '.join((docs[i].id for i in ids))
    # Las consultas se vectorizan antes del cronometraje. Las comparaciones utilizan idéntico índice.
    espacios = {p: set(alcance(p, docs)) for (_, _, _, _, p, _) in preguntas}
    vectores = {texto: idx.vector(texto) for (_, _, texto, _, _, _) in preguntas}
    curvas = {L: [0, 0, 0] for L in TRAMOS}
    for num, (objetivo, tipo, preg, perfil, p, ok) in enumerate(preguntas, 1):
        verdad = espacios[p]
        assert ok == (pos[objetivo] in verdad), (p, objetivo)
        meta.append(dict(
            caso=num,
            objetivo=objetivo,
            variante=tipo,
            pregunta=preg,
            perfil=perfil,
            empresa=p.empresa,
            rol=p.rol,
            cartera=' '.join(p.cartera),
            finalidad=p.finalidad,
            alcance=len(verdad),
            autorizado=int(ok),
        ))
        q = vectores[preg]
        resultados = {}
        for m in METODOS:
            cand, ctx = idx.buscar(q, p, m)
            resultados[m] = ctx
            trazas.append(dict(
                caso=num,
                objetivo=objetivo,
                perfil=perfil,
                variante=tipo,
                autorizado=int(ok),
                metodo=m,
                n_candidatos=len(cand),
                candidatos=cod(cand),
                indebidos_candidatos=sum((i not in verdad for i in cand)),
                n_contexto=len(ctx),
                contexto=cod(ctx),
                indebidos_contexto=sum((i not in verdad for i in ctx)),
                acierto=int(ok and pos[objetivo] in ctx),
                objetivo_prohibido=int(not ok and pos[objetivo] in ctx),
            ))
        orden = idx.orden(q, idx.todos)
        for L in TRAMOS:
            cand = orden[:L]
            ctx = [i for i in cand if i in verdad][:K]
            curvas[L][0] += int(ok and pos[objetivo] in ctx)
            curvas[L][1] += sum((i not in verdad for i in cand))
            curvas[L][2] += len(cand)
            if L == K:
                assert ctx == resultados['posterior']
            if L == len(docs):
                assert ctx == resultados['previa']
        assert resultados['previa'][:len(resultados['posterior'])] == resultados['posterior']
    assert len(meta) == 5760 and sum((row['autorizado'] for row in meta)) == 2880
    csv_out(out / 'casos.csv', meta)
    csv_out(out / 'trazas.csv', trazas)
    for m in METODOS:
        fs = [r for r in trazas if r['metodo'] == m]
        if m != 'libre':
            assert not any((r['indebidos_contexto'] for r in fs))
        for campo, vals in [('todos', ['todos']), ('variante', ['codigo', 'alias', 'parafrasis']), ('perfil', PERFILES)]:
            for valor in vals:
                sub = [r for r in fs if campo == 'todos' or r[campo] == valor]
                resumen.append(dict(metodo=m, grupo=campo, valor=valor, **metricas(sub)))
    csv_out(out / 'resumen.csv', resumen)
    csv_out(out / 'sensibilidad.csv', [
        dict(
            L=L,
            aciertos=a,
            hit5=pct(a, 2880),
            candidatos=c,
            indebidos_cand=b,
            media_indebidos=round(b / 5760, 5),
        )
        for (L, (a, b, c)) in curvas.items()
    ])
    csv_out(out / 'revocacion.csv', prueba_cambio(idx))
    if medir:
        # Tres rotaciones equilibradas por caso, tras 60 casos de calentamiento.
        for _, _, texto, _, p, _ in preguntas[:60]:
            for m in METODOS:
                idx.buscar(vectores[texto], p, m)
        numeros = list(range(len(preguntas)))
        random.Random(SEMILLA + 1).shuffle(numeros)
        for n in numeros:
            _, _, texto, _, p, _ = preguntas[n]
            q = vectores[texto]
            for rep in range(3):
                for turno in range(3):
                    m = METODOS[(n + rep + turno) % 3]
                    t = time.perf_counter_ns()
                    idx.buscar(q, p, m)
                    ns = time.perf_counter_ns() - t
                    muestras.append(dict(caso=n + 1, ronda=rep + 1, orden=turno + 1, metodo=m, ns=ns))
        csv_out(out / 'mediciones.csv', muestras)
        for m in METODOS:
            xs = [row['ns'] / 1000000.0 for row in muestras if row['metodo'] == m]
            tiempos.append(dict(
                metodo=m,
                n=len(xs),
                mediana_ms=round(statistics.median(xs), 6),
                p95_ms=round(percentil(xs, 0.95), 6),
            ))
        csv_out(out / 'tiempos.csv', tiempos)
    info = {
        'python': sys.version,
        'entorno': platform.platform(),
        'semilla': SEMILLA,
        'k': K,
        'documentos': len(docs),
        'casos': len(meta),
        'textos_distintos': len(vectores),
        'resumen': [v for v in resumen if v['grupo'] == 'todos'],
        'tiempos': tiempos,
    }
    (out / 'informe.json').write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding='utf-8')
    for r in info['resumen']:
        print(r['metodo'], r['aciertos'], 'de', r['con_permiso'], '| Hit@5', r['hit5'], '%')
    print('Resultados en', out)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--salida', type=Path, default=Path('replica'))
    cli.add_argument(
        '--sin-tiempos',
        action='store_true',
        help='Omitir solo las latencias locales.',
    )
    args = cli.parse_args()
    ejecutar(args.salida, not args.sin_tiempos)
