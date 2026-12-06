import uuid

from django.contrib.auth.models import AbstractUser
from django.db import models

from ..domain import auth_rules


class User(AbstractUser):
    """The single user table for the three roles (D-14, D-26).

    `username` always equals the normalized e-mail (kept so Django's auth machinery works).
    The role is stored here; STUDENT is the only role that can self-register.
    """
    ROLE_CHOICES = [(r, r) for r in auth_rules.ROLES]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=100, blank=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=auth_rules.STUDENT)
    email_verified = models.BooleanField(default=False)

    def get_full_name(self):
        return self.full_name or super().get_full_name()

    @property
    def student_no(self):
        """9-digit student number derived from the e-mail (read-only), or None for other roles."""
        return auth_rules.student_no_from_email(self.email)

    def __str__(self):
        return self.email
