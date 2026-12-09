from django.urls import path

from apps.documents import views

app_name = "documents"

urlpatterns = [
    path("", views.document_list_create, name="document-list-create"),
    path("<uuid:public_id>/versions/", views.document_add_version, name="document-add-version"),
    path("<uuid:public_id>/download/", views.document_download, name="document-download"),
]
