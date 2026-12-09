"""Django admin registrations for accounts models."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from accounts.models import LabStaff, Patient, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin configuration for custom User model."""

    list_display = ("username", "email", "mobile", "role", "is_active", "created_at")
    list_filter = ("role", "is_active", "is_staff")
    search_fields = ("username", "email", "mobile")
    fieldsets = BaseUserAdmin.fieldsets + (("Lab Role", {"fields": ("role", "mobile")}),)
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Contact & Role", {"fields": ("email", "mobile", "role")}),
    )


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    """Admin configuration for Patient profiles."""

    list_display = ("full_name", "user", "gender", "dob", "created_at")
    list_filter = ("gender",)
    search_fields = ("full_name", "user__email", "user__mobile")


@admin.register(LabStaff)
class LabStaffAdmin(admin.ModelAdmin):
    """Admin configuration for LabStaff profiles."""

    list_display = ("user", "designation", "created_at")
    search_fields = ("user__username", "designation")
