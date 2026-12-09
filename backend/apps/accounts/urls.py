from django.urls import path

from apps.accounts import views

app_name = "accounts"

urlpatterns = [
    path("csrf/", views.csrf_cookie, name="csrf"),
    path("me/", views.me, name="me"),
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("magic-link/request/", views.magic_link_request, name="magic-link-request"),
    path("magic-link/consume/", views.magic_link_consume, name="magic-link-consume"),
    path("logout/", views.logout_view, name="logout"),
]
