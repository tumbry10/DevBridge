from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from apps.content.models import PortfolioProject, Service


class StaticViewSitemap(Sitemap):
    priority = 0.8
    changefreq = "weekly"

    def items(self):
        return [
            "public:home",
            "public:about",
            "public:services",
            "public:portfolio",
            "public:process",
            "public:contact",
        ]

    def location(self, item):
        return reverse(item)


class ServiceSitemap(Sitemap):
    priority = 0.7
    changefreq = "weekly"

    def items(self):
        return Service.objects.filter(is_published=True, category__is_active=True)

    def lastmod(self, obj):
        return obj.updated_at


class PortfolioSitemap(Sitemap):
    priority = 0.7
    changefreq = "monthly"

    def items(self):
        return PortfolioProject.objects.filter(is_published=True)

    def lastmod(self, obj):
        return obj.updated_at

