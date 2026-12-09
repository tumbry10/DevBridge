from rest_framework import serializers

from apps.accounts.models import User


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
