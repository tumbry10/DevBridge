from django.urls import path

from apps.proposals import views

app_name = "proposals"

urlpatterns = [
    path("<uuid:public_id>/", views.proposal_detail, name="proposal-detail"),
    path("<uuid:public_id>/send/", views.proposal_send, name="proposal-send"),
    path("<uuid:public_id>/accept/", views.proposal_accept, name="proposal-accept"),
    path("<uuid:public_id>/decline/", views.proposal_decline, name="proposal-decline"),
]
