from django.urls import path

from apps.audit_logs import views

app_name = "audit_logs"

urlpatterns = [
    path("", views.audit_log_list, name="audit-log-list"),
]
