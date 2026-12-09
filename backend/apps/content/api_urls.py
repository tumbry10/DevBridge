from django.urls import path

from apps.content import api_views

app_name = "public_api"

urlpatterns = [
    path("services/", api_views.public_services_list, name="public-services"),
    path(
        "services/<slug:slug>/intake-questions/",
        api_views.public_service_intake_questions,
        name="public-service-intake-questions",
    ),
    path("portfolio/", api_views.public_portfolio_list, name="public-portfolio"),
    path("enquiries/", api_views.public_enquiry_create, name="public-enquiries"),
    path("guest-requests/", api_views.public_guest_request_create, name="public-guest-requests"),
]
