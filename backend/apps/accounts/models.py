from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone

from apps.core.exceptions import ConflictError
from apps.core.models import TimestampedModel, UUIDModel


class UserManager(BaseUserManager):
    """Custom manager using email as the unique identifier."""

    def create_user(
        self,
        email: str,
        password: str | None = None,
        **extra_fields,
    ) -> User:
        if not email:
            raise ValueError("An email address is required.")
        normalized_email = self.normalize_email(email).strip().lower()
        role = extra_fields.get("role", User.Role.CLIENT)

        if role == User.Role.ENGINEER and self.filter(role=User.Role.ENGINEER).exists():
            raise ConflictError(
                "An engineer account already exists. Only one engineer account is permitted.",
                code="ENGINEER_ALREADY_EXISTS",
            )

        user = self.model(email=normalized_email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra_fields) -> User:
        extra_fields.setdefault("role", User.Role.ENGINEER)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_email_verified", True)
        if not password:
            raise ValueError("Superusers must have a password.")
        return self.create_user(email=email, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, UUIDModel):
    """Custom email-based user supporting single ENGINEER and multiple CLIENT accounts."""

    class Role(models.TextChoices):
        ENGINEER = "ENGINEER", "Engineer"
        CLIENT = "CLIENT", "Client"

    email = models.EmailField(unique=True, max_length=254)
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.CLIENT, db_index=True)
    is_email_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    anonymised_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        ordering = ["-date_joined"]

    def __str__(self) -> str:
        return f"{self.email} ({self.role})"

    @property
    def is_engineer(self) -> bool:
        return self.role == self.Role.ENGINEER

    @property
    def is_client(self) -> bool:
        return self.role == self.Role.CLIENT


class ClientProfile(TimestampedModel):
    """Client profile details and private engineer-only internal notes."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="client_profile",
    )
    full_name = models.CharField(max_length=150)
    company_name = models.CharField(max_length=150, blank=True, default="")
    phone = models.CharField(max_length=50, blank=True, default="")
    address = models.TextField(blank=True, default="")
    timezone = models.CharField(max_length=64, default="Africa/Harare")
    internal_notes = models.TextField(blank=True, default="")

    def __str__(self) -> str:
        return self.full_name or self.user.email


class EngineerProfile(TimestampedModel):
    """Single engineer public and workspace profile."""

    class AvailabilityStatus(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available for new projects"
        LIMITED = "LIMITED", "Limited availability"
        BOOKED = "BOOKED", "Currently booked"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="engineer_profile",
    )
    display_name = models.CharField(max_length=150)
    professional_title = models.CharField(
        max_length=150,
        blank=True,
        default="Independent Software Engineer",
    )
    biography = models.TextField(blank=True, default="")
    approach_summary = models.TextField(blank=True, default="")
    location = models.CharField(max_length=150, blank=True, default="")
    availability_status = models.CharField(
        max_length=20,
        choices=AvailabilityStatus.choices,
        default=AvailabilityStatus.AVAILABLE,
    )
    availability_note = models.CharField(max_length=255, blank=True, default="")
    profile_image = models.ImageField(upload_to="profiles/", null=True, blank=True)
    contact_email = models.EmailField(blank=True, default="")
    professional_links = models.JSONField(default=dict, blank=True)
    skills = models.ManyToManyField("content.Skill", blank=True, related_name="engineers")

    def __str__(self) -> str:
        return self.display_name


class MagicLinkToken(models.Model):
    """Single-use, hashed, 15-minute expiry token for client login, guest verify, or invite."""

    class Purpose(models.TextChoices):
        LOGIN = "LOGIN", "Login"
        VERIFY_GUEST_REQUEST = "VERIFY_GUEST_REQUEST", "Verify Guest Request"
        INVITE = "INVITE", "Client Invite"

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="magic_link_tokens",
    )
    email = models.EmailField(max_length=254, db_index=True)
    token_hash = models.CharField(max_length=64, unique=True)
    purpose = models.CharField(max_length=32, choices=Purpose.choices)
    target_request_id = models.UUIDField(null=True, blank=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["email", "purpose", "expires_at"]),
        ]

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.expires_at

    @property
    def is_used(self) -> bool:
        return self.used_at is not None

    def __str__(self) -> str:
        return f"{self.purpose} token for {self.email}"
