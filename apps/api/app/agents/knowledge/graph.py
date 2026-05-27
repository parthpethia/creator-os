"""Knowledge graph for execution intelligence."""
from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4


@dataclass
class KnowledgeEdge:
    id: UUID
    source_type: str
    source_id: str
    target_type: str
    target_id: str
    edge_type: str
    weight: float = 1.0
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "source_type": self.source_type,
            "source_id": self.source_id,
            "target_type": self.target_type,
            "target_id": self.target_id,
            "edge_type": self.edge_type,
            "weight": round(self.weight, 4),
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }


class ExecutionKnowledgeGraph:
    def __init__(self) -> None:
        self._edges: list[KnowledgeEdge] = []
        self._index: dict[str, list[KnowledgeEdge]] = defaultdict(list)

    def link(
        self,
        *,
        source_type: str,
        source_id: str,
        target_type: str,
        target_id: str,
        edge_type: str,
        weight: float = 1.0,
        metadata: dict[str, Any] | None = None,
    ) -> KnowledgeEdge:
        edge = KnowledgeEdge(
            id=uuid4(),
            source_type=source_type,
            source_id=source_id,
            target_type=target_type,
            target_id=target_id,
            edge_type=edge_type,
            weight=weight,
            metadata=metadata or {},
        )
        self._edges.append(edge)
        self._index[f"{source_type}:{source_id}"].append(edge)
        self._index[f"{target_type}:{target_id}"].append(edge)
        return edge

    def record_workflow_outcome(
        self,
        *,
        workflow_id: UUID,
        strategy_id: UUID | None,
        outcome: str,
        score: float,
        creator_id: UUID | None,
        tool_names: list[str] | None = None,
    ) -> None:
        wf = str(workflow_id)
        self.link(
            source_type="workflow",
            source_id=wf,
            target_type="outcome",
            target_id=outcome,
            edge_type="completed_as",
            weight=score,
        )
        if strategy_id:
            sid = str(strategy_id)
            self.link(
                source_type="workflow",
                source_id=wf,
                target_type="strategy",
                target_id=sid,
                edge_type="used_strategy",
                weight=score,
            )
            self.link(
                source_type="strategy",
                source_id=sid,
                target_type="outcome",
                target_id=outcome,
                edge_type="produces",
                weight=score,
            )
        if creator_id:
            self.link(
                source_type="creator",
                source_id=str(creator_id),
                target_type="workflow",
                target_id=wf,
                edge_type="executed",
                weight=score,
            )
        for tool in tool_names or []:
            self.link(
                source_type="workflow",
                source_id=wf,
                target_type="tool",
                target_id=tool,
                edge_type="invoked_tool",
                weight=1.0,
            )

    def traverse(
        self,
        start_type: str,
        start_id: str,
        *,
        max_depth: int = 3,
        edge_types: set[str] | None = None,
    ) -> dict[str, Any]:
        start_key = f"{start_type}:{start_id}"
        visited: set[str] = set()
        queue: deque[tuple[str, int]] = deque([(start_key, 0)])
        nodes: list[dict[str, Any]] = []
        edges_out: list[dict[str, Any]] = []

        while queue:
            key, depth = queue.popleft()
            if key in visited or depth > max_depth:
                continue
            visited.add(key)
            typ, nid = key.split(":", 1)
            nodes.append({"type": typ, "id": nid, "depth": depth})
            for edge in self._index.get(key, []):
                if edge_types and edge.edge_type not in edge_types:
                    continue
                edges_out.append(edge.to_dict())
                if edge.source_type == typ and edge.source_id == nid:
                    nxt = f"{edge.target_type}:{edge.target_id}"
                else:
                    nxt = f"{edge.source_type}:{edge.source_id}"
                if nxt not in visited:
                    queue.append((nxt, depth + 1))

        return {
            "start": {"type": start_type, "id": start_id},
            "nodes": nodes,
            "edges": edges_out,
            "max_depth": max_depth,
        }

    def similarity_clusters(self, node_type: str = "strategy", min_weight: float = 0.5) -> list[dict[str, Any]]:
        neighbors: dict[str, set[str]] = defaultdict(set)
        for e in self._edges:
            if e.source_type == node_type and e.weight >= min_weight:
                neighbors[e.source_id].add(f"{e.target_type}:{e.target_id}")
            if e.target_type == node_type and e.weight >= min_weight:
                neighbors[e.target_id].add(f"{e.source_type}:{e.source_id}")

        clusters: list[dict[str, Any]] = []
        seen: set[str] = set()
        for node_id, nbs in neighbors.items():
            if node_id in seen:
                continue
            cluster = {node_id} | {x.split(":", 1)[0] for x in nbs}
            seen.add(node_id)
            clusters.append({"anchor": node_id, "related_count": len(nbs), "cluster_size": len(cluster)})
        clusters.sort(key=lambda c: -c["related_count"])
        return clusters[:20]

    def subgraph(self, limit: int = 200) -> dict[str, Any]:
        return {
            "edge_count": len(self._edges),
            "edges": [e.to_dict() for e in self._edges[-limit:]],
            "clusters": self.similarity_clusters(),
        }

    def strategy_relationships(self, strategy_id: str) -> dict[str, Any]:
        return self.traverse("strategy", strategy_id, max_depth=2)


@lru_cache
def get_knowledge_graph() -> ExecutionKnowledgeGraph:
    return ExecutionKnowledgeGraph()
