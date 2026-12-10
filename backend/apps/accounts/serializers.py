from rest_framework import serializers

from apps.accounts.models import ClientProfile, User


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    full_name = serializers.CharField(max_length=150)
    company_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default=""
    )
    password = serializers.CharField(
        write_only=True,
        required=False,
        allow_blank=True,
        min_length=8,
        style={"input_type": "password"},
    )


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, style={"input_type": "password"})


class UserMeSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    company_name = serializers.SerializerMethodField()
    display_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "public_id",
            "email",
            "role",
            "is_email_verified",
            "full_name",
            "company_name",
            "display_name",
            "date_joined",
        ]
        read_only_fields = fields

    def get_full_name(self, obj: User) -> str:
        if obj.is_client and hasattr(obj, "client_profile"):
            return obj.client_profile.full_name
        if obj.is_engineer and hasattr(obj, "engineer_profile"):
            return obj.engineer_profile.display_name
        return ""

    def get_company_name(self, obj: User) -> str:
        if obj.is_client and hasattr(obj, "client_profile"):
            return obj.client_profile.company_name
        return ""

    def get_display_name(self, obj: User) -> str:
        if obj.is_engineer and hasattr(obj, "engineer_profile"):
            return obj.engineer_profile.display_name
        if obj.is_client and hasattr(obj, "client_profile"):
            return obj.client_profile.full_name
        return obj.email


class MagicLinkRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class MagicLinkConsumeSerializer(serializers.Serializer):
    token = serializers.CharField(max_length=256)


class ClientProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    public_id = serializers.UUIDField(source="user.public_id", read_only=True)

    class Meta:
        model = ClientProfile
        fields = [
            "public_id",
            "email",
            "full_name",
            "company_name",
            "phone",
            "address",
            "timezone",
            "updated_at",
        ]
        read_only_fields = ["public_id", "email", "updated_at"]


class ClientProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    company_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=50, required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    timezone = serializers.CharField(max_length=64, required=False)


class ClientInviteSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)
    full_name = serializers.CharField(max_length=150)
    company_name = serializers.CharField(
        max_length=150, required=False, allow_blank=True, default=""
    )
    internal_notes = serializers.CharField(required=False, allow_blank=True, default="")


class ClientInternalNotesSerializer(serializers.Serializer):
    internal_notes = serializers.CharField(allow_blank=True)


class WorkspaceClientSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="client_profile.full_name", read_only=True, default="")
    company_name = serializers.CharField(
        source="client_profile.company_name", read_only=True, default=""
    )
    phone = serializers.CharField(source="client_profile.phone", read_only=True, default="")
    internal_notes = serializers.CharField(
        source="client_profile.internal_notes", read_only=True, default=""
    )
    requests_count = serializers.SerializerMethodField()
    projects_count = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "public_id",
            "email",
            "is_active",
            "is_email_verified",
            "date_joined",
            "full_name",
            "company_name",
            "phone",
            "internal_notes",
            "requests_count",
            "projects_count",
        ]
        read_only_fields = fields

    def get_requests_count(self, obj: User) -> int:
        return obj.service_requests.count()

    def get_projects_count(self, obj: User) -> int:
        return obj.projects.count()
