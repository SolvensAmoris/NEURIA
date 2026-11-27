"""NEURÍA / DAX v4.6. Integration implementation; DAX v4.5 remains untouched.

Causal concurrency is a classification input, not proof of a semantic relation.
Clipping metrics count actual clamp operations, not proximity to a boundary.
"""
from __future__ import annotations

from collections import defaultdict, deque
from copy import deepcopy
from dataclasses import dataclass, field
from enum import Enum
from itertools import combinations
from math import isfinite
from typing import Dict, List, Optional, Set, Tuple


class DataTag(Enum):
    OBS = "OBS"
    INF = "INF"
    PRED = "PRED"


class TipoCiclo(Enum):
    RECURRENTE = "recurrente"
    ESTRUCTURAL = "estructural"


class VCRelation(Enum):
    BEFORE = "BEFORE"
    AFTER = "AFTER"
    EQUAL = "EQUAL"
    CONCURRENT = "CONCURRENT"
    UNKNOWN = "UNKNOWN"


def comparar_relojes(a: Optional[Dict[str, int]], b: Optional[Dict[str, int]]) -> VCRelation:
    """Compare valid vector clocks. Missing/malformed clocks are UNKNOWN, never concurrent."""
    if not isinstance(a, dict) or not isinstance(b, dict) or not a or not b:
        return VCRelation.UNKNOWN
    if any(not isinstance(k, str) or not k or isinstance(v, bool) or not isinstance(v, int) or v < 0
           for clock in (a, b) for k, v in clock.items()):
        return VCRelation.UNKNOWN
    keys = set(a) | set(b)
    less = any(a.get(k, 0) < b.get(k, 0) for k in keys)
    greater = any(a.get(k, 0) > b.get(k, 0) for k in keys)
    if less and greater:
        return VCRelation.CONCURRENT
    if less:
        return VCRelation.BEFORE
    if greater:
        return VCRelation.AFTER
    return VCRelation.EQUAL


@dataclass
class Evento:
    id: str
    tipo: str
    payload: dict
    tag: DataTag
    conf: float
    vector_clock: Dict[str, int] = field(default_factory=dict)
    intencional: bool = False

    def vc_relacion(self, other: "Evento") -> VCRelation:
        return comparar_relojes(self.vector_clock, other.vector_clock)

    def vc_concurrente(self, other: "Evento") -> bool:
        """Compatibility boolean; UNKNOWN deliberately maps to False."""
        return self.vc_relacion(other) is VCRelation.CONCURRENT


@dataclass
class DAXNode:
    id: str
    evento: Optional[Evento] = None
    deps: Set[str] = field(default_factory=set)
    is_super: bool = False
    inner_nodes: List["DAXNode"] = field(default_factory=list)
    cerrado: bool = False
    tipo_ciclo: Optional[TipoCiclo] = None
    clasificacion_relacional: Optional[str] = None
    resultado_punto_fijo: Optional[dict] = None

    @property
    def conf(self) -> float:
        if self.evento:
            return self.evento.conf
        if self.inner_nodes:
            return min(n.conf for n in self.inner_nodes)
        return 1.0


def ciclo_es_OBS_puro(ciclo: List[str], nodes: Dict[str, DAXNode]) -> bool:
    return all(nodes[n].evento is not None and nodes[n].evento.tag is DataTag.OBS for n in ciclo)


def ciclo_es_intencional(ciclo: List[str], nodes: Dict[str, DAXNode]) -> bool:
    return all(nodes[n].evento is not None and nodes[n].evento.intencional for n in ciclo)


def clasificar_relacion(ciclo: List[str], nodes: Dict[str, DAXNode]) -> str:
    """REL_CANDIDATE requires all events intentional and every pair VC-concurrent.

    It is only a candidate: semantic/dialogical evidence is not established by vector clocks.
    """
    events = [nodes[n].evento for n in ciclo]
    if any(e is None for e in events):
        return "INDETERMINATE"
    if any(e.tag is not DataTag.OBS for e in events):
        return "NOT_OBS_REL"
    intentional = all(e.intencional for e in events)
    relations = [comparar_relojes(a.vector_clock, b.vector_clock)
                 for a, b in combinations(events, 2)]
    if not relations or any(r is VCRelation.UNKNOWN for r in relations):
        return "INDETERMINATE" if intentional else "UNVERIFIED_CONCURRENCY"
    all_concurrent = all(r is VCRelation.CONCURRENT for r in relations)
    if intentional and all_concurrent:
        return "REL_CANDIDATE"
    if all_concurrent and not intentional:
        return "CONCURRENT_NON_INTENTIONAL"
    if intentional and any(r in (VCRelation.BEFORE, VCRelation.AFTER) for r in relations):
        return "CAUSAL_ORDERED_NOT_REL"
    if intentional:
        return "EQUAL_CLOCKS_NOT_REL"
    return "CAUSAL_OR_EQUAL_NOT_REL"


def _cycle_type(ciclo: List[str], nodes: Dict[str, DAXNode]) -> TipoCiclo:
    explicit = {nodes[n].tipo_ciclo for n in ciclo if nodes[n].tipo_ciclo is not None}
    if len(explicit) > 1:
        raise ValueError("A single SCC cannot declare conflicting TipoCiclo values")
    if explicit:
        return next(iter(explicit))
    if any(nodes[n].evento and "agua" in nodes[n].evento.tipo.lower() for n in ciclo):
        return TipoCiclo.RECURRENTE
    return TipoCiclo.ESTRUCTURAL


def desenrollar(ciclo: List[str], nodes: Dict[str, DAXNode], vueltas: int = 3) -> List[str]:
    """Expand recurrence for analysis while preserving original events by deep-copying each occurrence."""
    if vueltas < 1:
        raise ValueError("vueltas must be >= 1")
    ordered = sorted(ciclo)
    expanded: List[str] = []
    originals = {nid: nodes[nid] for nid in ordered}
    member_set = set(ordered)
    external_in = set().union(*(set(nodes[nid].deps) - member_set for nid in ordered))
    external_out = {nid: set() for nid in ordered}
    for source, node in list(nodes.items()):
        if source not in member_set:
            for target in node.deps & member_set:
                external_out[target].add(source)
    for turn in range(1, vueltas + 1):
        for nid in ordered:
            new_id = f"{nid}_{turn}"
            original = originals[nid]
            nodes[new_id] = DAXNode(id=new_id, evento=deepcopy(original.evento), deps=set())
            if expanded:
                nodes[new_id].deps.add(expanded[-1])
            else:
                nodes[new_id].deps.update(external_in)
            expanded.append(new_id)
    # Explicitly record the closure, then leave the finite analytical window acyclic.
    if expanded:
        nodes[expanded[-1]].deps.add(expanded[0])
        nodes[expanded[-1]].deps.discard(expanded[0])
    for nid in ordered:
        del nodes[nid]
        for dependent in external_out[nid]:
            nodes[dependent].deps.discard(nid)
            nodes[dependent].deps.add(expanded[-1])
    return expanded


def condensar_como_super_nodo_cerrado(ciclo: List[str], nodes: Dict[str, DAXNode],
                                       clasificacion: Optional[str] = None) -> str:
    members = set(ciclo)
    super_id = "ANILLO_" + "_".join(sorted(ciclo))
    inner = [nodes[n] for n in sorted(ciclo)]
    external_dependencies: Set[str] = set()
    for nid in members:
        external_dependencies.update(d for d in nodes[nid].deps if d not in members)
    for nid in members:
        del nodes[nid]
    for node in nodes.values():
        if node.deps & members:
            node.deps = (node.deps - members) | {super_id}
    nodes[super_id] = DAXNode(
        id=super_id, deps=external_dependencies, is_super=True,
        inner_nodes=inner, cerrado=True, tipo_ciclo=TipoCiclo.ESTRUCTURAL,
        clasificacion_relacional=clasificacion,
    )
    return super_id


def auditar_convergencia(convergencia: bool, total_valores: int, valores_recortados: int,
                         umbral: float = 0.5) -> dict:
    if total_valores < 0 or valores_recortados < 0 or valores_recortados > total_valores:
        raise ValueError("Invalid clipping counts")
    if total_valores == 0:
        return {"convergencia": bool(convergencia), "total_valores": 0,
                "valores_recortados": 0, "tasa_recorte": 0.0,
                "convergencia_real": False, "resultado": "INDETERMINADO SIN VALORES"}
    tasa = valores_recortados / total_valores
    real = bool(convergencia) and not (tasa > umbral)
    return {
        "convergencia": bool(convergencia),
        "total_valores": total_valores,
        "valores_recortados": valores_recortados,
        "tasa_recorte": tasa,
        "convergencia_real": real,
        "resultado": "CONVERGENCIA REAL" if real else (
            "PERSISTENCIA FALSA" if convergencia and tasa > umbral else "NO CONVERGIÓ"
        ),
    }


def ejecutar_fijo(super_nodo: DAXNode, limite: float = 10.0, max_iter: int = 8,
                  tol: float = 1e-3, umbral_recorte: float = 0.5) -> dict:
    if not isfinite(limite) or limite <= 0 or max_iter < 1 or tol < 0:
        raise ValueError("Invalid fixed-point parameters")
    total = clipped = 0
    prev = {n.id: float(n.evento.payload.get("valor", 0))
            for n in super_nodo.inner_nodes if n.evento}
    converged = False
    iterations = 0
    for iterations in range(1, max_iter + 1):
        for node in super_nodo.inner_nodes:
            if node.evento is None:
                continue
            old = float(node.evento.payload.get("valor", 0))
            peers = [float(other.evento.payload["valor"])
                     for other in super_nodo.inner_nodes
                     if other.id != node.id and other.evento and "valor" in other.evento.payload]
            if not peers:
                continue
            raw = sum(peers) / len(peers) * 0.8 + old * 0.2
            bounded = max(-limite, min(limite, raw))
            total += 1
            if bounded != raw:
                clipped += 1
            node.evento.payload["valor"] = bounded
        curr = {n.id: float(n.evento.payload.get("valor", 0))
                for n in super_nodo.inner_nodes if n.evento}
        delta = max((abs(curr[k] - prev.get(k, 0)) for k in curr), default=0.0)
        prev = curr
        if delta < tol:
            converged = True
            break
    result = auditar_convergencia(converged, total, clipped, umbral_recorte)
    result["iteraciones_ejecutadas"] = iterations
    result["limite"] = limite
    return result


def kosaraju_iterative(nodes: Dict[str, DAXNode]) -> List[List[str]]:
    visited: Set[str] = set()
    order: List[str] = []
    for start in sorted(nodes):
        if start in visited:
            continue
        stack = [(start, iter(sorted(d for d in nodes[start].deps if d in nodes)))]
        visited.add(start)
        while stack:
            vertex, children = stack[-1]
            try:
                child = next(children)
                if child not in visited:
                    visited.add(child)
                    stack.append((child, iter(sorted(d for d in nodes[child].deps if d in nodes))))
            except StopIteration:
                order.append(vertex)
                stack.pop()
    reverse: Dict[str, List[str]] = defaultdict(list)
    for nid, node in nodes.items():
        for dep in node.deps:
            if dep in nodes:
                reverse[dep].append(nid)
    visited.clear()
    components = []
    for start in reversed(order):
        if start in visited:
            continue
        component, queue = [], [start]
        visited.add(start)
        while queue:
            vertex = queue.pop()
            component.append(vertex)
            for child in sorted(reverse[vertex]):
                if child not in visited:
                    visited.add(child)
                    queue.append(child)
        components.append(sorted(component))
    return components


def kahn(nodes: Dict[str, DAXNode]) -> Tuple[List[str], bool]:
    indegree = {n: 0 for n in nodes}
    adjacency: Dict[str, List[str]] = defaultdict(list)
    for nid, node in nodes.items():
        for dep in node.deps:
            if dep in nodes:
                adjacency[dep].append(nid)
                indegree[nid] += 1
    queue = deque(sorted(n for n, degree in indegree.items() if degree == 0))
    order = []
    while queue:
        current = queue.popleft()
        order.append(current)
        for child in sorted(adjacency[current]):
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)
    return order, len(order) == len(nodes)


class StarkCore:
    def __init__(self, max_transformations: int = 1000):
        self.nodes: Dict[str, DAXNode] = {}
        self.max_transformations = max_transformations
        self.audit_log: List[dict] = []

    def add(self, node: DAXNode) -> None:
        self.nodes[node.id] = node

    def evaluar(self) -> List[str]:
        transformations = 0
        while True:
            order, is_dag = kahn(self.nodes)
            if is_dag:
                return order
            components = kosaraju_iterative(self.nodes)
            cycles = [c for c in components if len(c) > 1 or c[0] in self.nodes[c[0]].deps]
            if not cycles:
                raise RuntimeError("Graph is cyclic but no cyclic SCC was found")
            cycle = cycles[0]
            if transformations >= self.max_transformations:
                raise RuntimeError("DAX transformation limit exceeded")
            transformations += 1
            tags = {self.nodes[n].evento.tag for n in cycle if self.nodes[n].evento}
            if DataTag.PRED in tags:
                candidates = [n for n in cycle if self.nodes[n].evento and self.nodes[n].evento.tag is DataTag.PRED]
                weakest = min(candidates, key=lambda n: (self.nodes[n].conf, n))
                internal = sorted(d for d in self.nodes[weakest].deps if d in cycle)
                if not internal:
                    source = next((n for n in sorted(cycle) if weakest in self.nodes[n].deps), None)
                    if source is None:
                        raise RuntimeError("No internal edge available to break PRED cycle")
                    self.nodes[source].deps.remove(weakest)
                else:
                    self.nodes[weakest].deps.remove(internal[0])
                self.audit_log.append({"cycle": cycle, "action": "BREAK_PRED_EDGE", "node": weakest})
                continue
            if all(self.nodes[n].evento and self.nodes[n].evento.tag is DataTag.OBS for n in cycle):
                kind = _cycle_type(cycle, self.nodes)
                if kind is TipoCiclo.RECURRENTE:
                    expanded = desenrollar(cycle, self.nodes, vueltas=3)
                    self.audit_log.append({"cycle": cycle, "action": "UNROLL_RECURRENCE", "expanded": expanded})
                    continue
            relation = clasificar_relacion(cycle, self.nodes)
            sid = condensar_como_super_nodo_cerrado(cycle, self.nodes, relation)
            fixed_point = ejecutar_fijo(self.nodes[sid])
            self.nodes[sid].resultado_punto_fijo = fixed_point
            self.audit_log.append({"cycle": cycle, "action": "CONDENSE_CLOSED", "super_node": sid,
                                   "relation": relation, "tipo_ciclo": "ESTRUCTURAL",
                                   "fixed_point": fixed_point})
