from __future__ import annotations

import hashlib
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import AuthenticatedActor
from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import Case, CaseActivity
from app.db.models_consent import CaseDocument
from app.schemas.consent import (
    CaseDocumentRequestCreate,
    CaseDocumentResponse,
    CaseDocumentVerifyRequest,
)

_UPLOAD_ROOT = Path(__file__).resolve().parents[2] / ".data" / "uploads"
_FILENAME_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _serialize_document(doc: CaseDocument) -> CaseDocumentResponse:
    return CaseDocumentResponse(
        id=doc.id,
        case_id=doc.case_id,
        title=doc.title,
        file_name=doc.file_name,
        content_type=doc.content_type,
        size_bytes=doc.size_bytes,
        sha256_hash=doc.sha256_hash,
        required_for_departments=list(doc.required_for_departments or []),
        verification_state=doc.verification_state,  # type: ignore[arg-type]
        verification_note=doc.verification_note,
        requested_by=doc.requested_by,
        uploaded_by=doc.uploaded_by,
        verified_by=doc.verified_by,
        verified_at=doc.verified_at,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


async def _ensure_approved_case(session: AsyncSession, case_id: uuid.UUID) -> Case:
    try:
        res = await session.execute(select(Case).where(Case.id == case_id))
        case = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Failed to query case record.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if case is None:
        raise AppError(
            code="case_not_found",
            message=f"Case '{case_id}' was not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if case.status != "approved_for_feature_02":
        raise AppError(
            code="invalid_case_state",
            message=(
                f"Case '{case_id}' is in status '{case.status}' and must be "
                "approved in Feature 01 before Feature 02 document operations."
            ),
            status_code=status.HTTP_409_CONFLICT,
        )
    return case


async def list_case_documents(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
) -> list[CaseDocumentResponse]:
    try:
        case_res = await session.execute(select(Case.id).where(Case.id == case_id))
        if case_res.scalar_one_or_none() is None:
            raise AppError(
                code="case_not_found",
                message=f"Case '{case_id}' was not found.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

        res = await session.execute(
            select(CaseDocument)
            .where(CaseDocument.case_id == case_id)
            .order_by(CaseDocument.created_at.desc())
        )
        docs = list(res.scalars().all())
    except AppError:
        raise
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load case documents.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return [_serialize_document(doc) for doc in docs]


async def create_case_document_request(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    payload: CaseDocumentRequestCreate,
) -> CaseDocumentResponse:
    await _ensure_approved_case(session, case_id)

    doc_id = uuid.uuid4()
    doc = CaseDocument(
        id=doc_id,
        case_id=case_id,
        title=payload.title,
        required_for_departments=payload.required_for_departments,
        verification_state="not_provided",
        verification_note=(payload.verification_note or "").strip() or None,
        requested_by=actor.actor_id,
    )
    activity = CaseActivity(
        case_id=case_id,
        event_type="document_requested",
        actor_type=actor.actor_type,
        actor_id=actor.actor_id,
        event_metadata={
            "document_id": str(doc_id),
            "title": payload.title,
            "departments": payload.required_for_departments,
        },
    )

    try:
        session.add(doc)
        session.add(activity)
        await session.commit()
        await session.refresh(doc)
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to persist document request.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return _serialize_document(doc)


async def upload_case_document(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    actor: AuthenticatedActor,
    settings: Settings,
    file: UploadFile,
    title: str | None = None,
    required_for_departments: list[str] | None = None,
    document_id: uuid.UUID | None = None,
    upload_root: Path | None = None,
) -> CaseDocumentResponse:
    await _ensure_approved_case(session, case_id)

    raw_name = Path(file.filename or "").name
    safe_name = _FILENAME_SAFE_RE.sub("_", raw_name).strip("._") or "document.bin"
    max_bytes = max(1, settings.max_upload_mb) * 1024 * 1024

    content = await file.read(max_bytes + 1)
    if not content:
        raise AppError(
            code="invalid_input",
            message="Uploaded document file is empty.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    if len(content) > max_bytes:
        raise AppError(
            code="invalid_input",
            message=f"Uploaded file exceeds maximum allowed size of {settings.max_upload_mb} MB.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        )

    sha256_hash = hashlib.sha256(content).hexdigest()
    now = datetime.now(UTC)

    doc: CaseDocument | None = None
    if document_id is not None:
        res = await session.execute(
            select(CaseDocument).where(
                CaseDocument.id == document_id,
                CaseDocument.case_id == case_id,
            )
        )
        doc = res.scalar_one_or_none()
        if doc is None:
            raise AppError(
                code="document_not_found",
                message=f"Document '{document_id}' was not found for case '{case_id}'.",
                status_code=status.HTTP_404_NOT_FOUND,
            )

    target_id = doc.id if doc is not None else uuid.uuid4()
    base_dir = (upload_root or _UPLOAD_ROOT) / str(case_id)
    base_dir.mkdir(parents=True, exist_ok=True)
    stored_file = base_dir / f"{target_id}_{safe_name}"
    stored_file.write_bytes(content)

    resolved_title = (title or "").strip() or (doc.title if doc else safe_name)
    normalized_depts = sorted(
        {d.strip().lower() for d in (required_for_departments or []) if d.strip()}
    )

    if doc is None:
        doc = CaseDocument(
            id=target_id,
            case_id=case_id,
            title=resolved_title[:200],
            file_name=safe_name[:255],
            content_type=(file.content_type or "application/octet-stream")[:128],
            size_bytes=len(content),
            storage_path=str(stored_file),
            sha256_hash=sha256_hash,
            required_for_departments=normalized_depts,
            verification_state="verification_required",
            uploaded_by=actor.actor_id,
        )
        session.add(doc)
    else:
        doc.title = resolved_title[:200]
        doc.file_name = safe_name[:255]
        doc.content_type = (file.content_type or "application/octet-stream")[:128]
        doc.size_bytes = len(content)
        doc.storage_path = str(stored_file)
        doc.sha256_hash = sha256_hash
        if normalized_depts:
            doc.required_for_departments = normalized_depts
        doc.verification_state = "verification_required"
        doc.uploaded_by = actor.actor_id
        doc.verified_by = None
        doc.verified_at = None
        doc.updated_at = now

    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="document_uploaded",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={
                "document_id": str(target_id),
                "size_bytes": len(content),
                "verification_state": "verification_required",
            },
        )
    )

    try:
        await session.commit()
        await session.refresh(doc)
    except SQLAlchemyError as exc:
        await session.rollback()
        stored_file.unlink(missing_ok=True)
        raise AppError(
            code="database_unavailable",
            message="Failed to save uploaded document metadata.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return _serialize_document(doc)


async def verify_case_document(
    *,
    session: AsyncSession,
    case_id: uuid.UUID,
    document_id: uuid.UUID,
    actor: AuthenticatedActor,
    payload: CaseDocumentVerifyRequest,
) -> CaseDocumentResponse:
    await _ensure_approved_case(session, case_id)

    try:
        res = await session.execute(
            select(CaseDocument).where(
                CaseDocument.id == document_id,
                CaseDocument.case_id == case_id,
            )
        )
        doc = res.scalar_one_or_none()
    except SQLAlchemyError as exc:
        raise AppError(
            code="database_unavailable",
            message="Unable to load document record.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    if doc is None:
        raise AppError(
            code="document_not_found",
            message=f"Document '{document_id}' was not found for case '{case_id}'.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    if doc.file_name is None and payload.verification_state == "approved":
        raise AppError(
            code="invalid_case_state",
            message="Cannot approve a document before a file has been uploaded.",
            status_code=status.HTTP_409_CONFLICT,
        )

    now = datetime.now(UTC)
    doc.verification_state = payload.verification_state
    doc.verification_note = (payload.verification_note or "").strip() or None
    doc.verified_by = actor.actor_id
    doc.verified_at = now
    doc.updated_at = now

    session.add(
        CaseActivity(
            case_id=case_id,
            event_type="document_verified",
            actor_type=actor.actor_type,
            actor_id=actor.actor_id,
            event_metadata={
                "document_id": str(doc.id),
                "verification_state": payload.verification_state,
            },
        )
    )

    try:
        await session.commit()
        await session.refresh(doc)
    except SQLAlchemyError as exc:
        await session.rollback()
        raise AppError(
            code="database_unavailable",
            message="Failed to update document verification state.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc

    return _serialize_document(doc)
