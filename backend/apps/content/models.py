from django.db import models
from django.urls import reverse

from apps.core.models import TimestampedModel


class SiteSettings(TimestampedModel):
    """Singleton site-wide branding, SEO, and operational copy managed in Django Admin."""

    site_name = models.CharField(max_length=120, default="DevBridge")
    tagline = models.CharField(
        max_length=255,
        default="Connecting business needs with software engineering solutions.",
    )
    default_currency = models.CharField(max_length=3, default="USD")
    expected_response_time_text = models.CharField(
        max_length=150,
        default="Within 1 business day (Monday–Friday, CAT)",
    )
    privacy_policy_url = models.URLField(blank=True, default="")
    scheduling_url = models.URLField(blank=True, default="")
    meta_description = models.CharField(
        max_length=300,
        default="Independent software engineer delivering tailored web applications, APIs, and business systems.",
    )
    og_image = models.ImageField(upload_to="site/", null=True, blank=True)

    class Meta:
        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"

    @classmethod
    def load(cls) -> "SiteSettings":
        obj = cls.objects.first()
        if obj is not None:
            return obj
        return cls()

    def __str__(self) -> str:
        return self.site_name


class ServiceCategory(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    description = models.TextField(blank=True, default="")
    display_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Service Categories"

    def __str__(self) -> str:
        return self.name


class Service(TimestampedModel):
    category = models.ForeignKey(
        ServiceCategory,
        on_delete=models.PROTECT,
        related_name="services",
    )
    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    summary = models.CharField(max_length=300)
    description = models.TextField()
    deliverables_summary = models.TextField(blank=True, default="")
    starting_price = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default="USD")
    estimated_days = models.PositiveIntegerField(null=True, blank=True)
    is_featured = models.BooleanField(default=False)
    is_published = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "title"]

    def get_absolute_url(self) -> str:
        return reverse("public:service-detail", kwargs={"slug": self.slug})

    def __str__(self) -> str:
        return self.title


class IntakeQuestion(models.Model):
    class FieldType(models.TextChoices):
        TEXT = "TEXT", "Short text"
        TEXTAREA = "TEXTAREA", "Long text"
        SELECT = "SELECT", "Single select"
        MULTISELECT = "MULTISELECT", "Multi select"
        BOOLEAN = "BOOLEAN", "Yes / No"

    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="intake_questions",
    )
    label = models.CharField(max_length=255)
    help_text = models.CharField(max_length=255, blank=True, default="")
    field_type = models.CharField(
        max_length=16,
        choices=FieldType.choices,
        default=FieldType.TEXT,
    )
    options = models.JSONField(default=list, blank=True)
    is_required = models.BooleanField(default=False)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self) -> str:
        return f"{self.service.title}: {self.label}"


class Technology(models.Model):
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=100, unique=True)
    category = models.CharField(max_length=80, blank=True, default="")

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Technologies"

    def __str__(self) -> str:
        return self.name


class PortfolioProject(TimestampedModel):
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    summary = models.CharField(max_length=300)
    problem = models.TextField()
    solution = models.TextField()
    result = models.TextField()
    client_label = models.CharField(max_length=120, blank=True, default="")
    technologies = models.ManyToManyField(Technology, blank=True, related_name="portfolio_projects")
    completion_date = models.DateField(null=True, blank=True)
    project_url = models.URLField(blank=True, default="")
    is_featured = models.BooleanField(default=False)
    is_published = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "-completion_date", "title"]

    def get_absolute_url(self) -> str:
        return reverse("public:portfolio-detail", kwargs={"slug": self.slug})

    def __str__(self) -> str:
        return self.title


class PortfolioImage(models.Model):
    portfolio_project = models.ForeignKey(
        PortfolioProject,
        on_delete=models.CASCADE,
        related_name="images",
    )
    image = models.ImageField(upload_to="portfolio/")
    caption = models.CharField(max_length=255, blank=True, default="")
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "id"]

    def __str__(self) -> str:
        return f"{self.portfolio_project.title} image #{self.display_order}"


class Skill(models.Model):
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=80, blank=True, default="Engineering")
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["category", "display_order", "name"]

    def __str__(self) -> str:
        return self.name


class Experience(models.Model):
    role_title = models.CharField(max_length=150)
    organisation = models.CharField(max_length=150)
    location = models.CharField(max_length=120, blank=True, default="")
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    summary = models.TextField(blank=True, default="")
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["display_order", "-start_date"]

    def __str__(self) -> str:
        return f"{self.role_title} at {self.organisation}"


class Education(models.Model):
    qualification = models.CharField(max_length=180)
    institution = models.CharField(max_length=180)
    start_year = models.PositiveSmallIntegerField()
    end_year = models.PositiveSmallIntegerField(null=True, blank=True)
    summary = models.TextField(blank=True, default="")
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["display_order", "-start_year"]
        verbose_name_plural = "Education"

    def __str__(self) -> str:
        return f"{self.qualification} — {self.institution}"


class Testimonial(models.Model):
    author_name = models.CharField(max_length=120)
    author_role = models.CharField(max_length=120, blank=True, default="")
    company = models.CharField(max_length=120, blank=True, default="")
    quote = models.TextField()
    portfolio_project = models.ForeignKey(
        PortfolioProject,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="testimonials",
    )
    is_published = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "author_name"]

    def __str__(self) -> str:
        return f"{self.author_name} ({self.company or self.author_role})"


class FAQ(models.Model):
    question = models.CharField(max_length=255)
    answer = models.TextField()
    category = models.CharField(max_length=80, blank=True, default="General")
    display_order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["category", "display_order", "id"]
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"

    def __str__(self) -> str:
        return self.question
