"""Custom user manager supporting patient, staff, and superuser creation."""

from django.contrib.auth.base_user import BaseUserManager

from core.choices import Role


class UserManager(BaseUserManager):
    """Manager enforcing role assignment and required contact fields on User."""

    use_in_migrations = True

    def _create_user(self, username: str, email: str, mobile: str, password: str | None, **extra):
        """Validate required identifiers, hash password, and persist User."""
        if not username:
            raise ValueError("Username is required.")
        if not email:
            raise ValueError("Email address is required.")
        if not mobile:
            raise ValueError("Mobile number is required.")
        normalized_email = self.normalize_email(email)
        user = self.model(
            username=username.strip(),
            email=normalized_email,
            mobile=mobile.strip(),
            **extra,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(
        self, username: str, email: str, mobile: str, password: str | None = None, **extra
    ):
        """Create a standard patient user."""
        extra.setdefault("role", Role.PATIENT)
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(username, email, mobile, password, **extra)

    def create_patient(
        self, username: str, email: str, mobile: str, password: str | None = None, **extra
    ):
        """Create a user assigned to the PATIENT role."""
        extra["role"] = Role.PATIENT
        extra["is_staff"] = False
        extra["is_superuser"] = False
        return self._create_user(username, email, mobile, password, **extra)

    def create_staff(
        self, username: str, email: str, mobile: str, password: str | None = None, **extra
    ):
        """Create a user assigned to the STAFF role."""
        extra["role"] = Role.STAFF
        extra["is_staff"] = True
        extra["is_superuser"] = False
        return self._create_user(username, email, mobile, password, **extra)

    def create_superuser(
        self, username: str, email: str, mobile: str, password: str | None = None, **extra
    ):
        """Create an administrator superuser."""
        extra.setdefault("role", Role.ADMIN)
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if extra.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self._create_user(username, email, mobile, password, **extra)
