"""Knowledge graph API router for 1-3 hop Cypher discovery, search, and evidence provenance."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.auth.dependencies import get_current_user, require_roles
from app.auth.models import User
from app.core.neo4j_client import get_graph_service

router = APIRouter(prefix="/graph", tags=["Knowledge Graph"])
kg_v1_router = APIRouter(prefix="/knowledge-graph", tags=["Knowledge Graph"])


@kg_v1_router.get("/stats")
@router.get(
    "/stats",
    summary="Get knowledge graph node/edge statistics",
)
def graph_stats(_: User = Depends(get_current_user)) -> dict[str, Any]:
    """Return node counts by label and active graph backend."""
    return get_graph_service().get_stats()


@kg_v1_router.get("/search")
@router.get(
    "/search",
    summary="Search medical knowledge graph concepts, biomarkers, conditions, and guidelines",
)
def search_knowledge_graph(
    q: str = Query(..., min_length=1, max_length=100),
    limit: int = Query(default=25, ge=1, le=100),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Search graph nodes by name, feature key, or description."""
    results = get_graph_service().search_nodes(q, limit=limit)
    return {
        "query": q,
        "count": len(results),
        "results": results,
        "notice": "Knowledge graph relationships represent curated reference evidence, not automated medical diagnoses.",
    }


@kg_v1_router.get("/traverse")
@router.get(
    "/traverse",
    summary="Traverse 1-3 hops in the medical knowledge graph with edge provenance",
)
def traverse_knowledge_graph(
    feature_keys: list[str] = Query(
        default=["systolic_bp", "fasting_glucose", "hba1c", "ldl_cholesterol"],
        description="Feature keys or node IDs to anchor multi-hop traversal.",
    ),
    hops: int = Query(default=2, ge=1, le=3, description="Traversal depth (1-3 hops)."),
    limit_nodes: int = Query(default=45, ge=5, le=120),
    _: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Return subgraph nodes and evidence-linked edges (`source`, `citation`, `confidence`)."""
    return get_graph_service().traverse(
        feature_keys=feature_keys,
        hops=hops,
        limit_nodes=limit_nodes,
    )


@kg_v1_router.post("/seed")
@router.post(
    "/seed",
    summary="Seed Neo4j database from graph/seed_graph.cypher (Admin only)",
)
def seed_graph(_: User = Depends(require_roles("super_admin", "admin"))) -> dict[str, Any]:
    """Execute `graph/seed_graph.cypher` idempotently against Neo4j."""
    return get_graph_service().seed_neo4j_if_connected()
