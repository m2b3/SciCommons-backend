import time
import uuid

from django.contrib.contenttypes.fields import GenericRelation
from django.db import models
from django.utils.text import slugify

from myapp import settings
from users.models import HashtagRelation, User


class Community(models.Model):
    # PUBLIC = "public"
    # HIDDEN = "hidden"
    # LOCKED = "locked"
    PUBLIC = "public"
    PRIVATE = "private"
    HIDDEN = "hidden"
    COMMUNITY_TYPES = [(PUBLIC, "Public"), (HIDDEN, "Hidden"), (PRIVATE, "Private")]

    def get_upload_path(instance, filename):
        # Get file extension
        ext = filename.split(".")[-1]
        # Generate unique filename using article ID and timestamp
        unique_filename = f"{instance.id}_{uuid.uuid4().hex[:8]}_{int(time.time())}.{ext}"
        return f"community_images/{settings.ENVIRONMENT}/{unique_filename}"

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    type = models.CharField(max_length=10, choices=COMMUNITY_TYPES, default=PUBLIC)
    profile_pic_url = models.FileField(upload_to=get_upload_path, null=True)
    banner_pic_url = models.FileField(upload_to=get_upload_path, null=True)
    slug = models.SlugField(max_length=100, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    rules = models.JSONField(default=list)
    about = models.JSONField(default=dict)
    requires_admin_approval = models.BooleanField(default=False)
    community_settings = models.CharField(max_length=100, null=True, blank=True)

    admins = models.ManyToManyField(User, related_name="admin_communities")
    reviewers = models.ManyToManyField(User, related_name="reviewer_communities")
    moderators = models.ManyToManyField(User, related_name="moderator_communities")
    members = models.ManyToManyField(User, related_name="member_communities", through="Membership")

    hashtags = GenericRelation(HashtagRelation, related_query_name="communities")

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def is_member(self, user):
        return self.members.filter(pk=user.pk).exists()

    def is_admin(self, user):
        return self.admins.filter(pk=user.pk).exists()

    def get_user_role(self, user):
        """Get the user's highest role in this community."""
        if self.admins.filter(pk=user.pk).exists():
            return "admin"
        if self.moderators.filter(pk=user.pk).exists():
            return "moderator"
        if self.reviewers.filter(pk=user.pk).exists():
            return "reviewer"
        if self.members.filter(pk=user.pk).exists():
            return "member"
        return None

    @staticmethod
    def get_user_roles_bulk(user, community_ids):
        """Return dict {community_id: role_string} using 4 bulk queries
        instead of up to 4 queries per community."""
        if not community_ids:
            return {}
        admin_ids = set(Community.objects.filter(id__in=community_ids, admins=user).values_list("id", flat=True))
        mod_ids = set(Community.objects.filter(id__in=community_ids, moderators=user).values_list("id", flat=True))
        reviewer_ids = set(Community.objects.filter(id__in=community_ids, reviewers=user).values_list("id", flat=True))
        member_ids = set(Community.objects.filter(id__in=community_ids, members=user).values_list("id", flat=True))
        roles = {}
        for cid in community_ids:
            if cid in admin_ids:
                roles[cid] = "admin"
            elif cid in mod_ids:
                roles[cid] = "moderator"
            elif cid in reviewer_ids:
                roles[cid] = "reviewer"
            elif cid in member_ids:
                roles[cid] = "member"
        return roles

    def __str__(self):
        return self.name


class Membership(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    community = models.ForeignKey(Community, on_delete=models.CASCADE)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "community"], name="unique_community_membership"),
        ]


class Invitation(models.Model):
    ACCEPTED = "accepted"
    PENDING = "pending"
    REJECTED = "rejected"
    STATUS_CHOICES = [
        (ACCEPTED, "Accepted"),
        (PENDING, "Pending"),
        (REJECTED, "Rejected"),
    ]
    community = models.ForeignKey(Community, on_delete=models.CASCADE)
    email = models.EmailField(blank=True, null=True)
    username = models.CharField(max_length=150, blank=True, null=True)
    invited_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)

    def __str__(self):
        if self.email:
            return f"Invitation for {self.email} to {self.community.name}"
        elif self.username:
            return f"Invitation for {self.username} to {self.community.name}"
        return f"Invitation to {self.community.name}"


class JoinRequest(models.Model):
    APPROVED = "approved"
    PENDING = "pending"
    REJECTED = "rejected"
    STATUS_CHOICES = [
        (APPROVED, "Approved"),
        (PENDING, "Pending"),
        (REJECTED, "Rejected"),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    community = models.ForeignKey("Community", on_delete=models.CASCADE)
    requested_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING)
    rejection_timestamp = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user} requesting to join {self.community}"


class CommunityArticle(models.Model):
    SUBMITTED = "submitted"
    APPROVED_BY_ADMIN = "approved"
    UNDER_REVIEW = "under_review"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    PUBLISHED = "published"
    UNPUBLISHED = "unpublished"

    SUBMISSION_STATUS = [
        (SUBMITTED, "Submitted"),
        (APPROVED_BY_ADMIN, "Approved by Admin"),
        (UNDER_REVIEW, "Under Review"),
        (ACCEPTED, "Accepted"),
        (REJECTED, "Rejected"),
        (PUBLISHED, "Published"),
        (UNPUBLISHED, "Unpublished"),
    ]

    article = models.ForeignKey("articles.Article", on_delete=models.CASCADE, db_index=True)
    community = models.ForeignKey(Community, on_delete=models.CASCADE, db_index=True)
    status = models.CharField(max_length=20, choices=SUBMISSION_STATUS, default=SUBMITTED, db_index=True)
    submitted_at = models.DateTimeField(auto_now_add=True, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)

    assigned_reviewers = models.ManyToManyField(User, related_name="assigned_reviews", blank=True)
    assigned_moderator = models.ForeignKey(
        User,
        related_name="assigned_moderations",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    is_pseudonymous = models.BooleanField(default=False)

    class Meta:
        indexes = [
            models.Index(fields=["article", "community"]),
            models.Index(fields=["community", "status"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"{self.article.title} in {self.community.name} - " f"{self.get_status_display()}"
