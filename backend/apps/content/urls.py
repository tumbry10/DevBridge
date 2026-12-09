from django.urls import path

from apps.content import views

app_name = "public"

urlpatterns = [
    path("", views.home_view, name="home"),
    path("about/", views.about_view, name="about"),
    path("services/", views.services_view, name="services"),
    path("services/<slug:slug>/", views.service_detail_view, name="service-detail"),
    path("portfolio/", views.portfolio_view, name="portfolio"),
    path("portfolio/<slug:slug>/", views.portfolio_detail_view, name="portfolio-detail"),
    path("process/", views.process_view, name="process"),
    path("contact/", views.contact_view, name="contact"),
]
