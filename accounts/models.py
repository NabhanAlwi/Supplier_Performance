from django.contrib.auth.models import AbstractUser, UserManager as DjangoUserManager
from django.db import models


class Role(models.TextChoices):
    ADMIN = "admin", "Admin"
    OWNER = "owner", "Pemilik UMKM"
    STAFF = "staff", "Staf Pengadaan"


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra):
        extra.setdefault("role", Role.ADMIN)  # createsuperuser -> Admin sistem
        return super().create_superuser(username, email, password, **extra)


class User(AbstractUser):
    email = models.EmailField("Email", unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STAFF)
    # status akun = is_active (bawaan Django); password otomatis di-hash (PBKDF2).
    objects = UserManager()

    @property
    def display_name(self):
        return self.first_name or self.email
