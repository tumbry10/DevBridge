from django.urls import path

from apps.projects import views

app_name = "projects"

urlpatterns = [
    path("", views.project_list, name="project-list"),
    path("<uuid:public_id>/", views.project_detail, name="project-detail"),
    path("<uuid:public_id>/transition/", views.project_transition, name="project-transition"),
    path("<uuid:public_id>/complete/", views.project_complete, name="project-complete"),
    path(
        "<uuid:public_id>/milestones/<uuid:milestone_public_id>/start/",
        views.milestone_start,
        name="milestone-start",
    ),
    path(
        "<uuid:public_id>/milestones/<uuid:milestone_public_id>/submit/",
        views.milestone_submit,
        name="milestone-submit",
    ),
    path(
        "<uuid:public_id>/milestones/<uuid:milestone_public_id>/approve/",
        views.milestone_approve,
        name="milestone-approve",
    ),
    path(
        "<uuid:public_id>/milestones/<uuid:milestone_public_id>/request-changes/",
        views.milestone_request_changes,
        name="milestone-request-changes",
    ),
    path("<uuid:public_id>/tasks/", views.project_tasks, name="project-tasks"),
    path(
        "<uuid:public_id>/tasks/<uuid:task_public_id>/",
        views.project_task_detail,
        name="project-task-detail",
    ),
    path("<uuid:public_id>/updates/", views.project_updates, name="project-updates"),
    path(
        "<uuid:public_id>/change-requests/",
        views.project_change_requests,
        name="project-change-requests",
    ),
]
