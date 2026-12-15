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
        role = "Super Admin" if user.is_superuser else "Admin"
        return user, user.username, role, get_current_ip()
    return None, "System", "System", get_current_ip()


def _serialize_val(val):
    if val is None:
        return "None"
    return str(val)


@receiver(pre_save)
def capture_previous_state(sender, instance, **kwargs):
    if sender not in TRACKED_MODELS or not instance.pk:
        return
    try:
        instance._pre_save_instance = sender.objects.get(pk=instance.pk)
    except sender.DoesNotExist:
        instance._pre_save_instance = None


@receiver(post_save)
def log_model_save(sender, instance, created, **kwargs):
    if sender not in TRACKED_MODELS:
        return

    actor, username, role, ip_address = _get_actor_details()
    # Skip unauthenticated background login timestamp updates unless created/edited by an admin
    if actor is None and sender is User and not created:
        return

    model_label = sender.__name__
    obj_id = str(instance.pk)
    obj_repr = str(instance)[:250]
    changes = {}

    if created:
        action = AuditLog.ActionChoices.CREATE
        description = f"Created {model_label}: {obj_repr}"

        # Human-friendly domain descriptions
        if isinstance(instance, AssetAssignment):
            action = AuditLog.ActionChoices.ASSIGN
            description = (
                f"Assigned asset '{instance.asset.asset_tag} ({instance.asset.asset_name})' "
                f"to {instance.employee.full_name} ({instance.employee.department.department_name})"
            )
        elif isinstance(instance, MaintenanceLog):
            description = (
                f"Opened maintenance ticket #{instance.maintenance_id} for "
                f"'{instance.asset.asset_tag}' ({instance.get_status_display()})"
            )
        elif isinstance(instance, User):
            admin_type = "Super Admin" if instance.is_superuser else "Admin"
            description = f"Created new {admin_type} account '{instance.username}'"
    else:
        old_instance = getattr(instance, "_pre_save_instance", None)
        if old_instance:
            for field in instance._meta.fields:
                if field.name in IGNORED_FIELDS or field.primary_key:
                    continue
                old_val = getattr(old_instance, field.name)
                new_val = getattr(instance, field.name)
                if old_val != new_val:
                    changes[field.verbose_name.title()] = {
                        "old": _serialize_val(old_val),
                        "new": _serialize_val(new_val),
                    }

        if not changes:
            return  # Nothing meaningful changed

        action = AuditLog.ActionChoices.UPDATE
        changed_fields_str = ", ".join(changes.keys())
        description = f"Updated {model_label} '{obj_repr}' ({changed_fields_str})"

        # Special domain events on update
        if isinstance(instance, AssetAssignment) and "Returned Date" in changes:
            action = AuditLog.ActionChoices.RETURN
            description = (
                f"Returned asset '{instance.asset.asset_tag} ({instance.asset.asset_name})' "
                f"from {instance.employee.full_name}"
            )
        elif isinstance(instance, Asset) and "Status" in changes:
            action = AuditLog.ActionChoices.STATUS
            s_change = changes["Status"]
            description = f"Changed status of '{instance.asset_tag}' from {s_change['old']} → {s_change['new']}"
        elif isinstance(instance, User) and "Active" in changes:
            state = "activated" if instance.is_active else "deactivated"
            description = f"Account '{instance.username}' was {state}"

    AuditLog.objects.create(
        actor=actor,
        actor_username=username,
        actor_role=role,
        action=action,
        model_name=model_label,
        object_id=obj_id,
        object_repr=obj_repr,
        description=description,
        changes=changes,
        ip_address=ip_address,
    )


@receiver(post_delete)
def log_model_delete(sender, instance, **kwargs):
    if sender not in TRACKED_MODELS:
        return

    actor, username, role, ip_address = _get_actor_details()
    model_label = sender.__name__
    obj_id = str(instance.pk)
    obj_repr = str(instance)[:250]

    AuditLog.objects.create(
        actor=actor,
        actor_username=username,
        actor_role=role,
        action=AuditLog.ActionChoices.DELETE,
        model_name=model_label,
        object_id=obj_id,
        object_repr=obj_repr,
        description=f"Deleted {model_label}: {obj_repr}",
        changes={},
        ip_address=ip_address,
    )
