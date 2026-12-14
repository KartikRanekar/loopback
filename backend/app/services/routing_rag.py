from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Literal

from app.core.config import Settings
from app.schemas.routing import ConsultedSourceSchema, RoutingPolicyEvidence
from app.services.vector_store import get_chroma_client

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RagRetrievalResult:
    status: Literal["retrieved", "empty", "unavailable"]
    consulted_sources: list[ConsultedSourceSchema]
    evidence_by_department: dict[str, list[RoutingPolicyEvidence]]
    status_note: str


def retrieve_institutional_knowledge(
    *,
    settings: Settings,
    query_text: str,
    department_codes: list[str],
    n_results: int = 5,
) -> RagRetrievalResult:
    """Query ChromaDB collection if populated; never fabricate sources or citations."""
    if not query_text.strip():
        return RagRetrievalResult(
            status="empty",
            consulted_sources=[],
            evidence_by_department={},
            status_note="No verified query text available for knowledge retrieval.",
        )

    try:
        client = get_chroma_client()
        existing_names = {c.name for c in client.list_collections()}
        if settings.chroma_collection not in existing_names:
            return RagRetrievalResult(
                status="empty",
                consulted_sources=[],
                evidence_by_department={},
                status_note=(
                    f"ChromaDB collection '{settings.chroma_collection}' has not been "
                    "populated yet (0 institutional policy documents indexed)."
                ),
            )

        collection = client.get_collection(name=settings.chroma_collection)
        total_docs = collection.count()
        if total_docs == 0:
            return RagRetrievalResult(
                status="empty",
                consulted_sources=[],
                evidence_by_department={},
                status_note=(
                    f"ChromaDB collection '{settings.chroma_collection}' contains 0 documents."
                ),
            )

        res = collection.query(
            query_texts=[query_text],
            n_results=min(n_results, total_docs),
        )
    except Exception as exc:  # pragma: no cover - defensive around vector store I/O
        logger.warning("ChromaDB retrieval unavailable (%s)", type(exc).__name__)
        return RagRetrievalResult(
            status="unavailable",
            consulted_sources=[],
            evidence_by_department={},
            status_note="ChromaDB knowledge store is currently unavailable.",
        )

    docs_list = (res.get("documents") or [[]])[0]
    metas_list = (res.get("metadatas") or [[]])[0]

    consulted: list[ConsultedSourceSchema] = []
    evidence_by_dept: dict[str, list[RoutingPolicyEvidence]] = {}
    dept_set = {d.strip().lower() for d in department_codes}

    for idx, excerpt in enumerate(docs_list):
        if not excerpt or not str(excerpt).strip():
            continue
        meta = metas_list[idx] if idx < len(metas_list) and metas_list[idx] else {}
        doc_title = str(
            meta.get("document_title") or meta.get("title") or f"Policy Document #{idx + 1}"
        )
        dept_code = (
            str(meta.get("department_code") or meta.get("department") or "institutional")
            .strip()
            .lower()
        )
        effective_date = str(meta.get("effective_date")) if meta.get("effective_date") else None
        section = str(meta.get("section")) if meta.get("section") else None
        source_uri = str(meta.get("source_uri")) if meta.get("source_uri") else None
        clean_excerpt = str(excerpt).strip()[:500]

        consulted.append(
            ConsultedSourceSchema(
                documentTitle=doc_title,
                department=dept_code,
                effectiveDate=effective_date,
                excerpt=clean_excerpt,
            )
        )

        ev = RoutingPolicyEvidence(
            sourceDocument=doc_title,
            section=section,
            excerpt=clean_excerpt,
            sourceUri=source_uri,
        )
        if dept_code in dept_set:
            evidence_by_dept.setdefault(dept_code, []).append(ev)

    return RagRetrievalResult(
        status="retrieved" if consulted else "empty",
        consulted_sources=consulted,
        evidence_by_department=evidence_by_dept,
        status_note=(
            f"Retrieved {len(consulted)} institutional source excerpt(s) from ChromaDB."
            if consulted
            else "No matching institutional policy excerpts retrieved."
        ),
    )
