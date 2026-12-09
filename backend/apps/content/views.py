from collections import defaultdict

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render

from apps.content.models import (
    FAQ,
    Education,
    Experience,
    PortfolioProject,
    Service,
    Skill,
    Technology,
    Testimonial,
)
from apps.core.exceptions import DomainError
from apps.engagements.services import submit_enquiry


def _client_ip(request) -> str | None:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def home_view(request):
    featured_services = Service.objects.select_related("category").filter(
        is_published=True,
        is_featured=True,
        category__is_active=True,
    )[:6]
    featured_portfolio = PortfolioProject.objects.prefetch_related("technologies").filter(
        is_published=True,
        is_featured=True,
    )[:3]
    testimonials = Testimonial.objects.filter(is_published=True)[:3]
    return render(
        request,
        "public/home.html",
        {
            "featured_services": featured_services,
            "featured_portfolio": featured_portfolio,
            "testimonials": testimonials,
        },
    )


def about_view(request):
    skills_by_category = defaultdict(list)
    for skill in Skill.objects.all():
        skills_by_category[skill.category or "Engineering"].append(skill)

    experiences = Experience.objects.filter(is_published=True)
    education_list = Education.objects.filter(is_published=True)
    return render(
        request,
        "public/about.html",
        {
            "skills_by_category": dict(skills_by_category),
            "experiences": experiences,
            "education_list": education_list,
        },
    )


def services_view(request):
    services = Service.objects.select_related("category").filter(
        is_published=True,
        category__is_active=True,
    )
    return render(request, "public/services.html", {"services": services})


def service_detail_view(request, slug):
    service = get_object_or_404(
        Service.objects.select_related("category"),
        slug=slug,
        is_published=True,
        category__is_active=True,
    )
    return render(request, "public/service_detail.html", {"service": service})


def portfolio_view(request):
    active_tech = request.GET.get("technology", "").strip()
    projects = PortfolioProject.objects.prefetch_related("technologies", "images").filter(
        is_published=True
    )
    if active_tech:
        projects = projects.filter(technologies__slug=active_tech).distinct()

    technologies = Technology.objects.filter(portfolio_projects__is_published=True).distinct()
    return render(
        request,
        "public/portfolio.html",
        {
            "projects": projects,
            "technologies": technologies,
            "active_tech": active_tech,
        },
    )


def portfolio_detail_view(request, slug):
    project = get_object_or_404(
        PortfolioProject.objects.prefetch_related("technologies", "images", "testimonials"),
        slug=slug,
        is_published=True,
    )
    return render(request, "public/portfolio_detail.html", {"project": project})


def process_view(request):
    faqs_by_category = defaultdict(list)
    for faq in FAQ.objects.filter(is_published=True):
        faqs_by_category[faq.category or "General"].append(faq)
    return render(
        request,
        "public/process.html",
        {"faqs_by_category": dict(faqs_by_category)},
    )


def contact_view(request):
    submitted_enquiry = None
    error_message = ""
    form_data = {
        "name": "",
        "email": "",
        "company": "",
        "subject": "",
        "message": "",
        "utm_source": request.GET.get("utm_source", ""),
        "utm_medium": request.GET.get("utm_medium", ""),
        "utm_campaign": request.GET.get("utm_campaign", ""),
    }

    if request.method == "POST":
        for key in form_data:
            form_data[key] = request.POST.get(key, "").strip()
        consent = request.POST.get("consent") in {"on", "true", "1", "yes"}
        honeypot = request.POST.get("website", "")
        turnstile_token = request.POST.get("cf-turnstile-response", "")

        if (
            not form_data["name"]
            or not form_data["email"]
            or not form_data["subject"]
            or not form_data["message"]
        ):
            error_message = "Please complete all required fields."
        else:
            try:
                submitted_enquiry = submit_enquiry(
                    name=form_data["name"],
                    email=form_data["email"],
                    company=form_data["company"],
                    subject=form_data["subject"],
                    message=form_data["message"],
                    consent=consent,
                    honeypot=honeypot,
                    turnstile_token=turnstile_token,
                    utm_source=form_data["utm_source"],
                    utm_medium=form_data["utm_medium"],
                    utm_campaign=form_data["utm_campaign"],
                    ip_address=_client_ip(request),
                )
                form_data = {k: "" for k in form_data}
            except DomainError as exc:
                error_message = exc.message

    return render(
        request,
        "public/contact.html",
        {
            "submitted_enquiry": submitted_enquiry,
            "error_message": error_message,
            "form_data": form_data,
        },
    )


def robots_txt_view(request):
    admin_path = settings.ADMIN_URL_PATH.lstrip("/")
    lines = [
        "User-agent: *",
        "Allow: /",
        f"Disallow: /{admin_path}",
        "Disallow: /portal/",
        "Disallow: /workspace/",
        "Disallow: /api/",
        f"Sitemap: {request.build_absolute_uri('/sitemap.xml')}",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")
