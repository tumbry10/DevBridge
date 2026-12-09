from django.contrib import admin

from apps.core.models import ReferenceCounter


@admin.register(ReferenceCounter)
class ReferenceCounterAdmin(admin.ModelAdmin):
    list_display = ("prefix", "year", "last_number")
    list_filter = ("prefix", "year")
    readonly_fields = ("prefix", "year", "last_number")
