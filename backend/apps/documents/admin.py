from django.contrib import admin

from apps.documents.models import Document, DocumentVersion


class DocumentVersionInline(admin.TabularInline):
    model = DocumentVersion
    extra = 0
    readonly_fields = (
        "version_number",
        "stored_path",
        "original_filename",
        "mime_type",
        "size_bytes",
        "created_at",
    )


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "document_type",
        "visibility",
        "uploaded_by",
        "is_archived",
        "created_at",
    )
    list_filter = ("document_type", "visibility", "is_archived")
    inlines = [DocumentVersionInline]
