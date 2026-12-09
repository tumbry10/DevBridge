from django.contrib import admin

from apps.content.models import (
    FAQ,
    Education,
    Experience,
    IntakeQuestion,
    PortfolioImage,
    PortfolioProject,
    Service,
    ServiceCategory,
    SiteSettings,
    Skill,
    Technology,
    Testimonial,
)

admin.site.site_header = "DevBridge Content Admin"
admin.site.site_title = "DevBridge Admin"
admin.site.index_title = "Public Website & Content Management"


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    list_display = ("site_name", "default_currency", "expected_response_time_text", "updated_at")

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ServiceCategory)
class ServiceCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_order", "is_active")
    list_filter = ("is_active",)
    prepopulated_fields = {"slug": ("name",)}


class IntakeQuestionInline(admin.TabularInline):
    model = IntakeQuestion
    extra = 1


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "category",
        "starting_price",
        "currency",
        "is_featured",
        "is_published",
        "display_order",
    )
    list_filter = ("category", "is_featured", "is_published")
    search_fields = ("title", "summary")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [IntakeQuestionInline]


@admin.register(Technology)
class TechnologyAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "category")
    list_filter = ("category",)
    prepopulated_fields = {"slug": ("name",)}


class PortfolioImageInline(admin.TabularInline):
    model = PortfolioImage
    extra = 1


@admin.register(PortfolioProject)
class PortfolioProjectAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "client_label",
        "completion_date",
        "is_featured",
        "is_published",
        "display_order",
    )
    list_filter = ("is_featured", "is_published", "technologies")
    search_fields = ("title", "summary", "problem")
    prepopulated_fields = {"slug": ("title",)}
    filter_horizontal = ("technologies",)
    inlines = [PortfolioImageInline]


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "display_order")
    list_filter = ("category",)


@admin.register(Experience)
class ExperienceAdmin(admin.ModelAdmin):
    list_display = ("role_title", "organisation", "start_date", "end_date", "is_published")
    list_filter = ("is_published",)


@admin.register(Education)
class EducationAdmin(admin.ModelAdmin):
    list_display = ("qualification", "institution", "start_year", "end_year", "is_published")
    list_filter = ("is_published",)


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("author_name", "company", "is_published", "display_order")
    list_filter = ("is_published",)


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("question", "category", "is_published", "display_order")
    list_filter = ("category", "is_published")

