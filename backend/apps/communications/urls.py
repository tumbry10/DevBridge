from django.urls import path

from apps.communications import views

app_name = "communications"

urlpatterns = [
    path("", views.conversation_list_create, name="conversation-list-create"),
    path("<uuid:public_id>/messages/", views.conversation_messages, name="conversation-messages"),
]
