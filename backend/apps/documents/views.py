from django.db.models import Q
from django.http import FileResponse
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.permissions import IsClientOrEngineer
from apps.core.exceptions import NotFoundError
from apps.core.pagination import StandardPagination
from apps.core.scoping import scope_for_user
from apps.documents.models import Document
from apps.documents.serializers import (
    DocumentSerializer,
    DocumentUploadSerializer,
    DocumentVersionSerializer,
    DocumentVersionUploadSerializer,
)
from apps.documents.services import (
    add_document_version,
    create_document,
    get_authorized_download_version,
)
from apps.engagements.models import ServiceRequest
from apps.projects.models import Project, Visibility


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _scoped_documents(user):
    qs = Document.objects.select_related(
        "request", "request__client", "project", "project__client"
    ).prefetch_related("versions", "versions__uploaded_by")
    if user.is_engineer:
        return qs
    return qs.filter(
        Q(request__client=user) | Q(project__client=user),
        visibility=Visibility.CLIENT,
    )


@extend_schema(methods=["GET"], responses={200: DocumentSerializer(many=True)})
@extend_schema(
    methods=["POST"],
    request=DocumentUploadSerializer,
    responses={201: DocumentSerializer},
)
@api_view(["GET", "POST"])
@permission_classes([IsClientOrEngineer])
@parser_classes([MultiPartParser, FormParser])
def document_list_create(request):
    """List scoped documents (filtering out INTERNAL for clients) or upload a new document."""
    if request.method == "GET":
        qs = _scoped_documents(request.user)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs, request)
        return paginator.get_paginated_response(DocumentSerializer(page, many=True).data)

    serializer = DocumentUploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data

    request_obj = None
    project_obj = None
    if data.get("request_public_id"):
        request_obj = (
            scope_for_user(ServiceRequest.objects.all(), request.user, owner_field="client")
            .filter(public_id=data["request_public_id"])
            .first()
        )
        if request_obj is None:
            raise NotFoundError("Service request not found.")
    if data.get("project_public_id"):
        project_obj = (
            scope_for_user(Project.objects.all(), request.user, owner_field="client")
            .filter(public_id=data["project_public_id"])
            .first()
        )
        if project_obj is None:
            raise NotFoundError("Project not found.")

    doc = create_document(
        uploaded_by=request.user,
        uploaded_file=data["file"],
        title=data.get("title", ""),
        request_obj=request_obj,
        project_obj=project_obj,
        document_type=data.get("document_type", Document.DocumentType.ATTACHMENT),
        visibility=data.get("visibility", Visibility.CLIENT),
        ip_address=_client_ip(request),
    )
    doc = _scoped_documents(request.user).get(pk=doc.pk)
    return Response(DocumentSerializer(doc).data, status=status.HTTP_201_CREATED)


@extend_schema(
    request=DocumentVersionUploadSerializer,
    responses={201: DocumentVersionSerializer},
)
@api_view(["POST"])
@permission_classes([IsClientOrEngineer])
@parser_classes([MultiPartParser, FormParser])
def document_add_version(request, public_id):
    """Upload a new version for an existing scoped Document."""
    doc = _scoped_documents(request.user).filter(public_id=public_id).first()
    if doc is None:
        raise NotFoundError("Document not found.")

    serializer = DocumentVersionUploadSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    version = add_document_version(
        uploaded_by=request.user,
        document=doc,
        uploaded_file=serializer.validated_data["file"],
        ip_address=_client_ip(request),
    )
    return Response(DocumentVersionSerializer(version).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsClientOrEngineer])
def document_download(request, public_id):
    """Authorised private file download with ownership and visibility checks."""
    doc = _scoped_documents(request.user).filter(public_id=public_id).first()
    if doc is None:
        raise NotFoundError("Document not found.")

    version_param = request.query_params.get("version")
    version_number = int(version_param) if version_param and version_param.isdigit() else None

    version, file_path = get_authorized_download_version(
        user=request.user,
        document=doc,
        version_number=version_number,
    )
    response = FileResponse(
        file_path.open("rb"),
        as_attachment=True,
        filename=version.original_filename,
        content_type=version.mime_type,
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response
