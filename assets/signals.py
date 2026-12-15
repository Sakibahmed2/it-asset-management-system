from django.contrib.auth import get_user_model
from django.db.models.signals import pre_save, post_save, post_delete
from django.dispatch import receiver
from .middleware import get_current_user, get_current_ip
from .models import (
    AuditLog,
    Asset,
    AssetAssignment,
    MaintenanceLog,
    Employee,
    Department,
    AssetTypeCategory,
    AssetType,
    ServiceLocation,
)

User = get_user_model()

TRACKED_MODELS = (
    Asset,
    AssetAssignment,
    MaintenanceLog,
    Employee,
    Department,
    AssetTypeCategory,
    AssetType,
    ServiceLocation,
    User,
)

IGNORED_FIELDS = {"password", "last_login", "updated_at", "created_at"}


def _get_actor_details():
    user = get_current_user()
    if user and user.is_authenticated:
        role = 'Super Admin' if user.is_superuser else 'Admin'
        return user, user.username, role, get_current_ip()
    return None, "System", 'System', get_current_ip()

def serialize_value(val):
    if val is None:
        return None
    return str(val)

@receiver(pre_save)
def capture_previous_state(sender, instance, **kwargs):
    if sender not in TRACKED_MODELS or not instance.pk:
        return
    try:
        instance._pre_save_instance = sender.objects.get(pk=instance.pk)
    except sender.DoesNotExist:
        instance._pre_save_instance = None

    