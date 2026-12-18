"""Neo4j Cypher knowledge graph client with deterministic local Cypher fallback.

Connects to Neo4j via the official `neo4j` driver when configured and reachable.
When running offline/locally without a Neo4j container, parses `graph/seed_graph.cypher`
into an in-memory NetworkX MultiDiGraph so 1-3 hop traversals and edge-level
evidence provenance remain fully functional and verifiable.
"""

from __future__ import annotations

import ast
import logging
import re
from pathlib import Path
from typing import Any

import networkx as nx
from neo4j import GraphDatabase

from app.core.config import get_settings

logger = logging.getLogger("medigraph.graph")

NODE_MERGE_RE = re.compile(
    r"MERGE\s*\(:(?P<label>\w+)\s*\{(?P<props>[^}]+)\}\)\s*;",
    re.MULTILINE,
)
EDGE_BLOCK_RE = re.compile(
    r"MATCH\s*\((?P<v1>\w+):(?P<l1>\w+)\s*\{id:'(?P<id1>[^']+)'\}\)\s*,\s*"
    r"\((?P<v2>\w+):(?P<l2>\w+)\s*\{id:'(?P<id2>[^']+)'\}\)\s*\r?\n"
    r"MERGE\s*\((?P=v1)\)-\[:(?P<rel>\w+)\s*\{(?P<props>[^}]+)\}\]->\((?P=v2)\)\s*;",
    re.MULTILINE,
)


def _parse_cypher_props(raw: str) -> dict[str, Any]:
    """Parse flat Cypher map literal `{k:'v', num:0.9}` into Python dict."""
    # Quote only unquoted map keys (at start of string or right after a comma outside quotes)
    quoted = re.sub(
        r"(^|,)\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*:",
        r"\1 '\2':",
        raw.strip(),
    )
    quoted = re.sub(r":\s*true\b", ": True", quoted)
    quoted = re.sub(r":\s*false\b", ": False", quoted)
    return ast.literal_eval("{" + quoted + "}")


class KnowledgeGraphService:
    """Unified interface for Neo4j Cypher queries and seed-graph fallback."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._driver = None
        self._fallback_graph: nx.MultiDiGraph | None = None

    def _try_neo4j_driver(self):
        if not self._settings.NEO4J_PASSWORD:
            return None
        if self._driver is not None:
            return self._driver
        try:
            driver = GraphDatabase.driver(
                self._settings.NEO4J_URI,
                auth=(self._settings.NEO4J_USER, self._settings.NEO4J_PASSWORD),
            )
            driver.verify_connectivity()
            self._driver = driver
            return driver
        except Exception as exc:
            logger.info("Neo4j unreachable (%s); using parsed Cypher seed graph.", exc)
            return None

    def _get_fallback_graph(self) -> nx.MultiDiGraph:
        if self._fallback_graph is not None:
            return self._fallback_graph

        g = nx.MultiDiGraph()
        seed_path = Path(self._settings.GRAPH_SEED_PATH)
        if not seed_path.exists():
            logger.warning("Graph seed file not found at %s", seed_path)
            self._fallback_graph = g
            return g

        text = seed_path.read_text(encoding="utf-8")
        for m in NODE_MERGE_RE.finditer(text):
            label = m.group("label")
            props = _parse_cypher_props(m.group("props"))
            node_id = props["id"]
            g.add_node(node_id, label=label, **props)

        for m in EDGE_BLOCK_RE.finditer(text):
            id1 = m.group("id1")
            id2 = m.group("id2")
            rel = m.group("rel")
            props = _parse_cypher_props(m.group("props"))
            if id1 in g and id2 in g:
                g.add_edge(id1, id2, type=rel, **props)

        self._fallback_graph = g
        logger.info(
            "Loaded in-memory Cypher seed graph: %d nodes, %d edges",
            g.number_of_nodes(),
            g.number_of_edges(),
        )
        return g

    def seed_neo4j_if_connected(self) -> dict[str, Any]:
        """Execute `graph/seed_graph.cypher` statements against live Neo4j."""
        driver = self._try_neo4j_driver()
        if driver is None:
            g = self._get_fallback_graph()
            return {
                "backend": "in_memory_cypher_seed",
                "nodes": g.number_of_nodes(),
                "edges": g.number_of_edges(),
            }
        seed_path = Path(self._settings.GRAPH_SEED_PATH)
        statements = [
            s.strip()
            for s in seed_path.read_text(encoding="utf-8").split(";")
            if s.strip() and not s.strip().startswith("//")
        ]
        with driver.session() as session:
            for stmt in statements:
                # Strip leading comment lines inside statement
                cleaned = "\n".join(
                    line for line in stmt.splitlines() if not line.strip().startswith("//")
                ).strip()
                if cleaned:
                    session.run(cleaned)
            count_rec = session.run(
                "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS edges"
            ).single()
        return {
            "backend": "neo4j",
            "nodes": int(count_rec["nodes"]) if count_rec else 0,
            "edges": int(count_rec["edges"]) if count_rec else 0,
        }

    def get_stats(self) -> dict[str, Any]:
        """Return node and edge counts plus label breakdown."""
        driver = self._try_neo4j_driver()
        if driver is not None:
            with driver.session() as session:
                rec = session.run(
                    "MATCH (n) WITH count(n) AS nodes MATCH ()-[r]->() RETURN nodes, count(r) AS edges"
                ).single()
                lbls = session.run(
                    "MATCH (n) RETURN labels(n)[0] AS label, count(n) AS cnt"
                ).data()
            return {
                "backend": "neo4j",
                "total_nodes": int(rec["nodes"]) if rec else 0,
                "total_edges": int(rec["edges"]) if rec else 0,
                "by_label": {row["label"]: row["cnt"] for row in lbls},
            }

        g = self._get_fallback_graph()
        by_label: dict[str, int] = {}
        for _, attrs in g.nodes(data=True):
            lbl = attrs.get("label", "Unknown")
            by_label[lbl] = by_label.get(lbl, 0) + 1
        return {
            "backend": "in_memory_cypher_seed",
            "total_nodes": g.number_of_nodes(),
            "total_edges": g.number_of_edges(),
            "by_label": by_label,
        }

    def traverse(
        self,
        feature_keys: list[str],
        hops: int = 2,
        limit_nodes: int = 45,
    ) -> dict[str, Any]:
        """Perform 1-3 hop clinical knowledge graph traversal from feature keys."""
        clamped_hops = max(1, min(3, hops))
        clean_keys = [k.strip() for k in feature_keys if k and k.strip()]
        if not clean_keys:
            clean_keys = ["systolic_bp", "fasting_glucose", "hba1c", "ldl_cholesterol"]

        driver = self._try_neo4j_driver()
        if driver is not None:
            cypher = f"""
            MATCH (start)
            WHERE start.feature_key IN $keys OR start.id IN $keys
            MATCH p = (start)-[*1..{clamped_hops}]-(end)
            WITH nodes(p) AS ns, relationships(p) AS rs
            UNWIND ns AS n
            WITH collect(DISTINCT n)[0..$limit_nodes] AS nodes_list, collect(rs) AS raw_rels
            UNWIND raw_rels AS rel_arr
            UNWIND rel_arr AS r
            WITH nodes_list, collect(DISTINCT r) AS rels_list
            RETURN
              [n IN nodes_list | {{
                id: n.id,
                label: labels(n)[0],
                name: n.name,
                feature_key: n.feature_key,
                category: coalesce(n.category, n.domain, n.system, n.acuity, ''),
                description: coalesce(n.description, n.organization, '')
              }}] AS nodes,
              [r IN rels_list | {{
                id: startNode(r).id + '-' + type(r) + '-' + endNode(r).id,
                source_id: startNode(r).id,
                target_id: endNode(r).id,
                type: type(r),
                source: r.source,
                citation: r.citation,
                evidence_level: r.evidence_level,
                confidence: r.confidence,
                mechanism: r.mechanism
              }}] AS edges
            """
            with driver.session() as session:
                rec = session.run(
                    cypher, keys=clean_keys, limit_nodes=limit_nodes
                ).single()
            if rec:
                return {
                    "backend": "neo4j",
                    "hops": clamped_hops,
                    "seed_keys": clean_keys,
                    "nodes": rec["nodes"],
                    "edges": rec["edges"],
                }

        # Deterministic BFS on parsed Cypher graph (supports undirected 1-3 hop discovery)
        g = self._get_fallback_graph()
        seed_ids = [
            nid
            for nid, attrs in g.nodes(data=True)
            if attrs.get("feature_key") in clean_keys or nid in clean_keys
        ]
        if not seed_ids:
            seed_ids = ["B01", "B05", "B06", "B12"]

        visited: set[str] = set(seed_ids)
        frontier: set[str] = set(seed_ids)
        for _ in range(clamped_hops):
            next_frontier: set[str] = set()
            for u in frontier:
                if u not in g:
                    continue
                neighbors = set(g.successors(u)) | set(g.predecessors(u))
                for v in neighbors:
                    if v not in visited and len(visited) + len(next_frontier) < limit_nodes:
                        next_frontier.add(v)
            visited |= next_frontier
            frontier = next_frontier

        nodes_out: list[dict[str, Any]] = []
        for nid in sorted(visited):
            attrs = g.nodes[nid]
            nodes_out.append(
                {
                    "id": nid,
                    "label": attrs.get("label", "Node"),
                    "name": attrs.get("name", nid),
                    "feature_key": attrs.get("feature_key"),
                    "category": attrs.get("category")
                    or attrs.get("domain")
                    or attrs.get("system")
                    or attrs.get("acuity")
                    or "",
                    "description": attrs.get("description")
                    or attrs.get("organization")
                    or "",
                    "is_seed": nid in seed_ids,
                }
            )

        edges_out: list[dict[str, Any]] = []
        seen_edge_keys: set[str] = set()
        for u, v, data in g.edges(data=True):
            if u in visited and v in visited:
                ek = f"{u}-{data.get('type')}-{v}"
                if ek in seen_edge_keys:
                    continue
                seen_edge_keys.add(ek)
                edges_out.append(
                    {
                        "id": ek,
                        "source_id": u,
                        "target_id": v,
                        "type": data.get("type", "RELATED_TO"),
                        "source": data.get("source", "Curated Clinical Graph"),
                        "citation": data.get("citation", ""),
                        "evidence_level": data.get("evidence_level", "Observational"),
                        "confidence": float(data.get("confidence", 0.85)),
                        "mechanism": data.get("mechanism", ""),
                    }
                )

        return {
            "backend": "in_memory_cypher_seed",
            "hops": clamped_hops,
            "seed_keys": clean_keys,
            "nodes": nodes_out,
            "edges": edges_out,
        }

    def search_nodes(self, query_text: str, limit: int = 25) -> list[dict[str, Any]]:
        """Search clinical knowledge graph nodes by name, label, category, or description."""
        q = query_text.strip().lower()
        if not q:
            return []
        driver = self._try_neo4j_driver()
        if driver is not None:
            cypher = """
            MATCH (n)
            WHERE toLower(coalesce(n.name, '')) CONTAINS $q
               OR toLower(coalesce(n.description, '')) CONTAINS $q
               OR toLower(coalesce(n.feature_key, '')) CONTAINS $q
            RETURN n.id AS id, labels(n)[0] AS label, n.name AS name,
                   n.feature_key AS feature_key,
                   coalesce(n.category, n.domain, n.system, n.acuity, '') AS category,
                   coalesce(n.description, n.organization, '') AS description
            LIMIT $limit
            """
            with driver.session() as session:
                return session.run(cypher, q=q, limit=limit).data()

        g = self._get_fallback_graph()
        matches: list[dict[str, Any]] = []
        for nid, attrs in g.nodes(data=True):
            hay = " ".join(
                str(attrs.get(k, "") or "")
                for k in ("name", "description", "feature_key", "category", "domain", "label")
            ).lower()
            if q in hay or q in nid.lower():
                matches.append(
                    {
                        "id": nid,
                        "label": attrs.get("label", "Node"),
                        "name": attrs.get("name", nid),
                        "feature_key": attrs.get("feature_key"),
                        "category": attrs.get("category") or attrs.get("domain") or "",
                        "description": attrs.get("description") or attrs.get("organization") or "",
                    }
                )
                if len(matches) >= limit:
                    break
        return matches


_graph_service = KnowledgeGraphService()


def get_graph_service() -> KnowledgeGraphService:
    """Return singleton KnowledgeGraphService."""
    return _graph_service
