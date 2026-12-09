"""Private versioned document validation, storage, and authorised download services."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import filetype
from django.conf import settings
from django.db import transaction
from django.db.models import Max

from apps.accounts.models import User
from apps.audit_logs.services import record_audit_log
from apps.core.exceptions import ForbiddenError, NotFoundError, ValidationDomainError
from apps.documents.models import Document, DocumentVersion
from apps.notifications.services import dispatch_notification
from apps.projects.models import Visibility

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB

ALLOWED_EXTENSIONS = {
    "pdf": {"pdf"},
    "png": {"png"},
    "jpg": {"jpg"},
    "jpeg": {"jpg"},
    "webp": {"webp"},
    "zip": {"zip"},
    "docx": {"zip", "docx"},
    "xlsx": {"zip", "xlsx"},
    "pptx": {"zip", "pptx"},
    "txt": set(),
    "csv": set(),
}

TEXT_EXTENSIONS = {"txt", "csv"}


def validate_uploaded_file(uploaded_file) -> tuple[str, str, int]:
    """Validate size (<= 20 MB), allowlisted extension, and magic bytes."""
    if uploaded_file is None:
        raise ValidationDomainError("A file is required.", fields={"file": ["File is required."]})

    size_bytes = getattr(uploaded_file, "size", 0) or 0
    if size_bytes <= 0:
        raise ValidationDomainError("Uploaded file is empty.", fields={"file": ["File is empty."]})
    if size_bytes > MAX_UPLOAD_BYTES:
        raise ValidationDomainError(
            "File exceeds the 20 MB maximum upload size.",
            fields={"file": ["Maximum file size is 20 MB."]},
        )

    original_name = os.path.basename(getattr(uploaded_file, "name", "") or "")
    ext = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationDomainError(
            f"File extension '.{ext}' is not allowed.",
            fields={"file": [f"Unsupported file type '.{ext}'."]},
        )

    header = uploaded_file.read(8192)
    uploaded_file.seek(0)

    if ext in TEXT_EXTENSIONS:
        if b"\x00" in header:
            raise ValidationDomainError(
                "Binary content detected in text file.",
                fields={"file": ["File content does not match a plain text/CSV document."]},
            )
        try:
            header.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationDomainError(
                "Text/CSV files must be valid UTF-8.",
                fields={"file": ["File must be valid UTF-8 text."]},
            ) from exc
        mime_type = "text/csv" if ext == "csv" else "text/plain"
        return original_name, mime_type, size_bytes

    kind = filetype.guess(header)
    if kind is None or kind.extension not in ALLOWED_EXTENSIONS[ext]:
        raise ValidationDomainError(
            "File content does not match its declared extension.",
            fields={"file": ["Invalid or spoofed file content detected."]},
        )

    return original_name, kind.mime, size_bytes


def _write_private_file(uploaded_file, ext: str) -> str:
    """Persist file under PRIVATE_MEDIA_ROOT using a randomised UUID filename."""
    root = Path(settings.PRIVATE_MEDIA_ROOT)
    root.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    destination = root / stored_name

    with destination.open("wb") as handle:
        for chunk in uploaded_file.chunks():
            handle.write(chunk)

    return stored_name


def create_document(
    *,
    uploaded_by: User,
    uploaded_file,
    title: str,
    request_obj=None,
    project_obj=None,
    document_type: str = Document.DocumentType.ATTACHMENT,
    visibility: str = Visibility.CLIENT,
    ip_address: str | None = None,
) -> Document:
    """Create a versioned private Document + version 1."""
    if bool(request_obj) == bool(project_obj):
        raise ValidationDomainError(
            "A document must belong to exactly one of a service request or a project.",
            fields={"target": ["Provide either request_public_id or project_public_id, not both."]},
        )

    owner_client = request_obj.client if request_obj else project_obj.client
    if uploaded_by.is_client:
        if owner_client is None or owner_client.id != uploaded_by.id:
            raise ForbiddenError("You do not have permission to upload to this engagement.")
        # Clients can only upload CLIENT-visible attachments
        resolved_visibility = Visibility.CLIENT
    else:
        resolved_visibility = visibility

    original_name, mime_type, size_bytes = validate_uploaded_file(uploaded_file)
    ext = original_name.rsplit(".", 1)[-1].lower()
    stored_path = _write_private_file(uploaded_file, ext)

    with transaction.atomic():
        doc = Document.objects.create(
            request=request_obj,
            project=project_obj,
            title=title.strip() or original_name,
            document_type=document_type,
            visibility=resolved_visibility,
            uploaded_by=uploaded_by,
        )
        DocumentVersion.objects.create(
            document=doc,
            version_number=1,
            stored_path=stored_path,
            original_filename=original_name,
            mime_type=mime_type,
            size_bytes=size_bytes,
            uploaded_by=uploaded_by,
        )
        record_audit_log(
            actor=uploaded_by,
            action="DOCUMENT_UPLOADED",
            object_type="Document",
            object_id=doc.public_id,
            description=f"Uploaded document '{doc.title}' v1 ({resolved_visibility}).",
            metadata={
                "size_bytes": size_bytes,
                "mime_type": mime_type,
                "visibility": resolved_visibility,
            },
            ip_address=ip_address,
        )

        if (
            uploaded_by.is_engineer
            and resolved_visibility == Visibility.CLIENT
            and doc.document_type == Document.DocumentType.DELIVERABLE
            and owner_client is not None
        ):
            dispatch_notification(
                recipient=owner_client,
                event_type="DELIVERABLE_UPLOADED",
                title=f"New deliverable uploaded: {doc.title}",
                message=f"A new deliverable '{doc.title}' is available for download in your portal.",
                deep_link=f"/portal/documents/{doc.public_id}",
            )
        return doc


def add_document_version(
    *,
    uploaded_by: User,
    document: Document,
    uploaded_file,
    ip_address: str | None = None,
) -> DocumentVersion:
    """Upload a new immutable version (v+1) for an existing Document."""
    owner_client = document.request.client if document.request else document.project.client
    if uploaded_by.is_client:
        if (
            document.visibility == Visibility.INTERNAL
            or owner_client is None
            or owner_client.id != uploaded_by.id
        ):
            raise NotFoundError("Document not found.")

    original_name, mime_type, size_bytes = validate_uploaded_file(uploaded_file)
    ext = original_name.rsplit(".", 1)[-1].lower()
    stored_path = _write_private_file(uploaded_file, ext)

    with transaction.atomic():
        locked = Document.objects.select_for_update().get(pk=document.pk)
        max_ver = (
            DocumentVersion.objects.filter(document=locked).aggregate(m=Max("version_number"))["m"]
            or 0
        )
        version = DocumentVersion.objects.create(
            document=locked,
            version_number=max_ver + 1,
            stored_path=stored_path,
            original_filename=original_name,
            mime_type=mime_type,
            size_bytes=size_bytes,
            uploaded_by=uploaded_by,
        )
        record_audit_log(
            actor=uploaded_by,
            action="DOCUMENT_VERSION_UPLOADED",
            object_type="Document",
            object_id=locked.public_id,
            description=f"Uploaded '{locked.title}' v{version.version_number}.",
            ip_address=ip_address,
        )
        return version


def get_authorized_download_version(
    *,
    user: User,
    document: Document,
    version_number: int | None = None,
) -> tuple[DocumentVersion, Path]:
    """Verify ownership + visibility and resolve the private file path."""
    if not user.is_engineer:
        owner_client = document.request.client if document.request else document.project.client
        if (
            document.visibility == Visibility.INTERNAL
            or owner_client is None
            or owner_client.id != user.id
        ):
            raise NotFoundError("Document not found.")

    qs = document.versions.all()
    version = qs.filter(version_number=version_number).first() if version_number else qs.first()
    if version is None:
        raise NotFoundError("Document version not found.")

    file_path = (Path(settings.PRIVATE_MEDIA_ROOT) / version.stored_path).resolve()
    root_path = Path(settings.PRIVATE_MEDIA_ROOT).resolve()
    if root_path not in file_path.parents or not file_path.exists():
        raise NotFoundError("Stored document file is unavailable.")

    return version, file_path
