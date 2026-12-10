from django.contrib import admin

from apps.proposals.models import (
    Proposal,
    ProposalDeliverable,
    ProposalMilestone,
    ProposalResponse,
    ProposalTemplate,
)


@admin.register(ProposalTemplate)
class ProposalTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "service", "updated_at")
    search_fields = ("name",)


class ProposalDeliverableInline(admin.TabularInline):
    model = ProposalDeliverable
    extra = 0


class ProposalMilestoneInline(admin.TabularInline):
    model = ProposalMilestone
    extra = 0


@admin.register(Proposal)
class ProposalAdmin(admin.ModelAdmin):
    list_display = (
        "reference",
        "version",
        "title",
        "request",
        "total_amount",
        "currency",
        "status",
        "valid_until",
    )
    list_filter = ("status", "currency")
    search_fields = ("reference", "title", "request__reference")
    readonly_fields = ("public_id", "reference", "sent_at", "created_at", "updated_at")
    inlines = [ProposalDeliverableInline, ProposalMilestoneInline]


@admin.register(ProposalResponse)
class ProposalResponseAdmin(admin.ModelAdmin):
    list_display = ("proposal", "client", "response", "ip_address", "responded_at")
    list_filter = ("response",)
    readonly_fields = (
        "proposal",
        "client",
        "response",
        "comments",
        "ip_address",
        "user_agent",
        "responded_at",
    )
