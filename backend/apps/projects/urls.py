from django.urls import path

from apps.projects import views

app_name = "projects"

urlpatterns = [
    path("", views.project_list, name="project-list"),
    path("<uuid:public_id>/", views.project_detail, name="project-detail"),
]
