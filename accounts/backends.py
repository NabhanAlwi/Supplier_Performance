from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailBackend(ModelBackend):
    """Login memakai email (FR-01, use case 3.2.1)."""
    def authenticate(self, request, username=None, password=None, **kwargs):
        User = get_user_model()
        if not username or not password:
            return None
        try:
            user = User.objects.get(email__iexact=username.strip())
        except User.DoesNotExist:
            User().set_password(password)  # samakan waktu respons (anti user-enumeration)
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
