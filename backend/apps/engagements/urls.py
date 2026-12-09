from django.urls import path

from apps.engagements import views

app_name = "engagements"

urlpatterns = [
    path("", views.request_list_create, name="request-list-create"),
    path("<uuid:public_id>/", views.request_detail, name="request-detail"),
    path("<uuid:public_id>/transition/", views.request_transition, name="request-transition"),
]
