import unittest
from dax_v46 import (
    DataTag, DAXNode, Evento, StarkCore, VCRelation,
    auditar_convergencia, comparar_relojes, clasificar_relacion,
    desenrollar, ejecutar_fijo,
)


def event(eid, kind="test", value=5, tag=DataTag.OBS, vc=None, intentional=False, conf=1.0):
    return Evento(eid, kind, {"valor": value}, tag, conf, vc or {}, intentional)


class VectorClockTests(unittest.TestCase):
    def test_disjoint_clocks_are_concurrent(self):
        self.assertIs(comparar_relojes({"a": 1}, {"b": 1}), VCRelation.CONCURRENT)

    def test_causal_order_is_not_concurrent(self):
        self.assertIs(comparar_relojes({"a": 1}, {"a": 2}), VCRelation.BEFORE)

    def test_equal_clocks_are_not_concurrent(self):
        self.assertIs(comparar_relojes({"a": 1}, {"a": 1}), VCRelation.EQUAL)

    def test_missing_or_invalid_clock_is_unknown(self):
        self.assertIs(comparar_relojes({}, {"a": 1}), VCRelation.UNKNOWN)
        self.assertIs(comparar_relojes({"a": -1}, {"b": 1}), VCRelation.UNKNOWN)
        self.assertFalse(event("x").vc_concurrente(event("y", vc={"a": 1})))

    def test_rel_requires_all_intentional_and_pairwise_concurrent(self):
        nodes = {"a": DAXNode("a", event("a", vc={"a": 1}, intentional=True)),
                 "b": DAXNode("b", event("b", vc={"b": 1}, intentional=True))}
        self.assertEqual(clasificar_relacion(["a", "b"], nodes), "REL_CANDIDATE")
        nodes["b"].evento.vector_clock = {"a": 2}
        self.assertEqual(clasificar_relacion(["a", "b"], nodes), "CAUSAL_ORDERED_NOT_REL")
        nodes["b"].evento.vector_clock = {"a": 1}
        self.assertEqual(clasificar_relacion(["a", "b"], nodes), "EQUAL_CLOCKS_NOT_REL")

    def test_three_event_cycle_checks_every_pair(self):
        nodes = {
            "a": DAXNode("a", event("a", vc={"a": 1}, intentional=True)),
            "b": DAXNode("b", event("b", vc={"b": 1}, intentional=True)),
            "c": DAXNode("c", event("c", vc={"c": 1}, intentional=True)),
        }
        self.assertEqual(clasificar_relacion(["a", "b", "c"], nodes), "REL_CANDIDATE")
        nodes["c"].evento.vector_clock = {"a": 2}
        self.assertEqual(clasificar_relacion(["a", "b", "c"], nodes), "CAUSAL_ORDERED_NOT_REL")

    def test_concurrent_sensors_are_not_automatically_conflict_or_rel(self):
        nodes = {"a": DAXNode("a", event("a", vc={"a": 1})),
                 "b": DAXNode("b", event("b", vc={"b": 1}))}
        self.assertEqual(clasificar_relacion(["a", "b"], nodes), "CONCURRENT_NON_INTENTIONAL")


class CycleTests(unittest.TestCase):
    def test_structural_cycle_condenses_and_keeps_external_dependency(self):
        sc = StarkCore()
        sc.add(DAXNode("external", event("ext")))
        sc.add(DAXNode("a", event("a"), deps={"c", "external"}))
        sc.add(DAXNode("b", event("b"), deps={"a"}))
        sc.add(DAXNode("c", event("c"), deps={"b"}))
        order = sc.evaluar()
        self.assertEqual(order, ["external", "ANILLO_a_b_c"])
        ring = sc.nodes[order[1]]
        self.assertTrue(ring.cerrado)
        self.assertIn("external", ring.deps)
        self.assertEqual(ring.resultado_punto_fijo["valores_recortados"], 0)

    def test_intentional_concurrent_cycle_is_only_rel_candidate(self):
        sc = StarkCore()
        sc.add(DAXNode("a", event("a", value=8, vc={"a": 1}, intentional=True), deps={"b"}))
        sc.add(DAXNode("b", event("b", value=8, vc={"b": 1}, intentional=True), deps={"a"}))
        result = sc.evaluar()
        ring = sc.nodes[result[0]]
        self.assertEqual(ring.clasificacion_relacional, "REL_CANDIDATE")
        self.assertTrue(ring.cerrado)

    def test_inf_cycle_condenses_without_claiming_rel(self):
        sc = StarkCore()
        sc.add(DAXNode("i1", event("i1", tag=DataTag.INF, vc={"a": 1}, intentional=True), deps={"i2"}))
        sc.add(DAXNode("i2", event("i2", tag=DataTag.INF, vc={"b": 1}, intentional=True), deps={"i1"}))
        result = sc.evaluar()
        ring = sc.nodes[result[0]]
        self.assertTrue(ring.cerrado)
        self.assertEqual(ring.clasificacion_relacional, "NOT_OBS_REL")

    def test_water_cycle_unrolls_to_finite_window(self):
        sc = StarkCore()
        sc.add(DAXNode("water", event("w1", kind="agua"), deps={"release"}))
        sc.add(DAXNode("release", event("w2", kind="agua"), deps={"water"}))
        result = sc.evaluar()
        self.assertEqual(len(result), 6)
        self.assertTrue(any(row["action"] == "UNROLL_RECURRENCE" for row in sc.audit_log))

    def test_unrolling_deep_copies_payloads(self):
        nodes = {"a": DAXNode("a", event("a", kind="agua")),
                 "b": DAXNode("b", event("b", kind="agua"))}
        expanded = desenrollar(["a", "b"], nodes, vueltas=2)
        nodes[expanded[0]].evento.payload["valor"] = 99
        self.assertEqual(nodes[expanded[2]].evento.payload["valor"], 5)

    def test_pred_cycle_breaks_one_internal_edge(self):
        sc = StarkCore()
        sc.add(DAXNode("a", event("a", tag=DataTag.PRED, conf=.2), deps={"b"}))
        sc.add(DAXNode("b", event("b", tag=DataTag.OBS), deps={"a"}))
        self.assertEqual(len(sc.evaluar()), 2)
        self.assertEqual(sc.audit_log[0]["action"], "BREAK_PRED_EDGE")


class ClippingTests(unittest.TestCase):
    def test_exactly_half_clipped_does_not_cross_strict_threshold(self):
        result = auditar_convergencia(True, 10, 5)
        self.assertTrue(result["convergencia_real"])
        self.assertEqual(result["resultado"], "CONVERGENCIA REAL")

    def test_empty_observation_set_is_indeterminate(self):
        result = auditar_convergencia(True, 0, 0)
        self.assertFalse(result["convergencia_real"])
        self.assertEqual(result["resultado"], "INDETERMINADO SIN VALORES")

    def test_more_than_half_clipped_is_false_persistence(self):
        result = auditar_convergencia(True, 100, 51)
        self.assertFalse(result["convergencia_real"])
        self.assertEqual(result["resultado"], "PERSISTENCIA FALSA")

    def test_near_limit_is_not_counted_as_clipping(self):
        ring = DAXNode("ring", inner_nodes=[
            DAXNode("a", event("a", value=9.99)),
            DAXNode("b", event("b", value=9.99)),
        ], is_super=True, cerrado=True)
        result = ejecutar_fijo(ring, limite=10, max_iter=2)
        self.assertEqual(result["valores_recortados"], 0)

    def test_actual_clamping_is_counted(self):
        ring = DAXNode("ring", inner_nodes=[
            DAXNode("a", event("a", value=20)),
            DAXNode("b", event("b", value=20)),
        ], is_super=True, cerrado=True)
        result = ejecutar_fijo(ring, limite=10, max_iter=2)
        self.assertGreater(result["valores_recortados"], 0)


if __name__ == "__main__":
    unittest.main()
