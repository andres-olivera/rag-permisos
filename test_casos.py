"""Pruebas rápidas de los ejemplos y de la separación entre búsqueda y autorización."""
import unittest
from dataclasses import replace

from experimento import Indice, Persona, alcance, consultas, corpus, permite, prueba_cambio


class TestPermisos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = corpus()
        cls.idx = Indice(cls.docs)
        cls.casos = list(consultas(cls.docs))

    def test_precio_en_el_caso_27(self):
        objetivo, _, consulta, _, persona, autorizado = self.casos[26]
        self.assertTrue(autorizado)
        self.assertEqual(objetivo, "A01-E2")
        vector = self.idx.vector(consulta)
        ids = [d.id for d in self.docs]
        globales = self.idx.orden(vector, self.idx.todos)
        self.assertEqual(globales.index(ids.index(objetivo)) + 1, 8)
        _, posterior = self.idx.buscar(vector, persona, "posterior")
        _, previa = self.idx.buscar(vector, persona, "previa")
        self.assertEqual([ids[i] for i in posterior], ["A01-O2"])
        self.assertEqual(ids[previa[1]], objetivo)
        _, lista_amplia = self.idx.buscar(vector, persona, "posterior", 10)
        self.assertIn(ids.index(objetivo), lista_amplia)

    def test_misma_pregunta_distinto_lector(self):
        self.assertEqual(self.casos[0][2], self.casos[1][2])
        doc = next(d for d in self.docs if d.id == "A01-E1")
        self.assertFalse(permite(self.casos[0][4], doc))
        self.assertTrue(permite(self.casos[1][4], doc))

    def test_permiso_y_relevancia_en_el_caso_104(self):
        objetivo, _, consulta, _, persona, autorizado = self.casos[103]
        self.assertTrue(autorizado)
        orden = self.idx.orden(self.idx.vector(consulta), alcance(persona, self.docs))
        self.assertEqual(self.docs[orden[10]].id, objetivo)

    def test_denegacion_por_defecto(self):
        persona = Persona("A", "gestor", ("A01",))
        self.assertEqual(alcance(None, self.docs), ())
        self.assertEqual(alcance(replace(persona, activa=False), self.docs), ())
        self.assertEqual(alcance(replace(persona, rol="ajeno"), self.docs), ())

    def test_revocacion(self):
        estados = prueba_cambio(self.idx)
        self.assertEqual([e["indebidos_ctx"] for e in estados], [0, 3, 0, 0])
        self.assertEqual([e["indebidos_cand"] for e in estados], [0, 3, 3, 0])


if __name__ == "__main__":
    unittest.main()
