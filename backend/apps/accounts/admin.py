from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.accounts.models import ClientProfile, EngineerProfile, MagicLinkToken, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    model = User
    list_display = ("email", "role", "is_email_verified", "is_active", "date_joined")
    list_filter = ("role", "is_email_verified", "is_active")
    search_fields = ("email",)
    ordering = ("-date_joined",)
    readonly_fields = ("public_id", "date_joined", "last_login", "anonymised_at")
    fieldsets = (
        (None, {"fields": ("public_id", "email", "password")}),
        (
            "Role & Status",
            {"fields": ("role", "is_email_verified", "is_active", "is_staff", "is_superuser")},
        ),
        ("Dates", {"fields": ("date_joined", "last_login", "anonymised_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "role", "password1", "password2", "is_active"),
            },
        ),
    )


@admin.register(ClientProfile)
class ClientProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "company_name", "user", "timezone", "created_at")
    search_fields = ("full_name", "company_name", "user__email")


@admin.register(EngineerProfile)
class EngineerProfileAdmin(admin.ModelAdmin):
    list_display = ("display_name", "professional_title", "availability_status", "user")


@admin.register(MagicLinkToken)
class MagicLinkTokenAdmin(admin.ModelAdmin):
    list_display = ("email", "purpose", "expires_at", "used_at", "created_at")
    list_filter = ("purpose",)
    readonly_fields = ("token_hash", "created_at")
