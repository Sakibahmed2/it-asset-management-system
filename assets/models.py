from django.db import models
from django.contrib.auth.models import User
from django.conf import settings


class AssetTypeCategory(models.Model):
    asset_type_category_id = models.AutoField(primary_key=True)
    asset_type_category_name = models.CharField(max_length=300, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "AssetTypeCategory"
        verbose_name = "Asset Type Category"
        verbose_name_plural = "Asset Type Categories"
        ordering = ["asset_type_category_name"]

    def __str__(self):
        return self.asset_type_category_name


class AssetType(models.Model):
    asset_type_id = models.AutoField(primary_key=True)
    category = models.ForeignKey(
        AssetTypeCategory, on_delete=models.PROTECT, related_name="asset_types"
    )
    asset_type_name = models.CharField(max_length=300)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "AssetType"
        verbose_name = "Asset Type"
        verbose_name_plural = "Asset Types"
        ordering = ["asset_type_name"]

    def __str__(self):
        return f"{self.asset_type_name} ({self.category.asset_type_category_name})"


class ServiceLocation(models.Model):
    service_location_id = models.AutoField(primary_key=True)
    service_location_name = models.CharField(max_length=300)
    address = models.CharField(max_length=500, blank=True, null=True)
    phone_number = models.CharField(max_length=50)
    email = models.EmailField(max_length=100, blank=True, null=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "ServiceLocation"
        verbose_name = "Service Location"
        verbose_name_plural = "Service Locations"
        ordering = ["service_location_name"]

    def __str__(self):
        return self.service_location_name


class Department(models.Model):
    department_id = models.AutoField(primary_key=True)
    department_name = models.CharField(max_length=200, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "Departments"
        verbose_name = "Department"
        verbose_name_plural = "Departments"
        ordering = ["department_name"]

    def __str__(self):
        return self.department_name


class Employee(models.Model):
    employee_id = models.AutoField(primary_key=True)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="employees"
    )
    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employee_profile",
        help_text="Optional: Link to a Django login account",
    )
    full_name = models.CharField(max_length=200)
    email = models.EmailField(max_length=200, unique=True)
    job_title = models.CharField(max_length=100, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "Employees"
        verbose_name = "Employee"
        verbose_name_plural = "Employees"
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name} ({self.department.department_name})"


class Asset(models.Model):
    class StatusChoices(models.TextChoices):
        AVAILABLE = "Available", "Available"
        ASSIGNED = "Assigned", "Assigned"
        IN_REPAIR = "In_Repair", "In Repair"
        RETIRED = "Retired", "Retired"
        DAMAGED = "Damaged", "Damaged"
        LOST = "Lost", "Lost"

    asset_id = models.AutoField(primary_key=True)
    asset_tag = models.CharField(max_length=50, unique=True)
    serial_no = models.CharField(max_length=100, unique=True)
    asset_name = models.CharField(max_length=200)
    asset_type = models.ForeignKey(
        AssetType, on_delete=models.PROTECT, related_name="assets"
    )
    service_location = models.ForeignKey(
        ServiceLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assets",
    )
    purchase_date = models.DateField(blank=True, null=True)
    purchase_cost = models.BigIntegerField(blank=True, null=True)
    warranty_expire = models.DateField(blank=True, null=True)
    status = models.CharField(
        max_length=20, choices=StatusChoices.choices, default=StatusChoices.AVAILABLE
    )
    note = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "Assets"
        verbose_name = "Asset"
        verbose_name_plural = "Assets"
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.asset_tag}] {self.asset_name}"


class AssetAssignment(models.Model):
    assignment_id = models.AutoField(primary_key=True)
    asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name="assignments"
    )
    employee = models.ForeignKey(
        Employee, on_delete=models.PROTECT, related_name="assignments"
    )
    assigned_date = models.DateTimeField(auto_now_add=True)
    expected_return_date = models.DateField(blank=True, null=True)
    returned_date = models.DateTimeField(blank=True, null=True)
    condition_on_assign = models.CharField(max_length=255, blank=True, null=True)
    condition_on_return = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        db_table = "AssetAssignments"
        verbose_name = "Asset Assignment"
        verbose_name_plural = "Asset Assignments"
        ordering = ["-assigned_date"]

    def __str__(self):
        return f"{self.asset.asset_tag} -> {self.employee.full_name}"

    @property
    def is_active_assignment(self):
        return self.returned_date is None


class MaintenanceLog(models.Model):
    class MaintenanceStatus(models.TextChoices):
        SCHEDULED = "Scheduled", "Scheduled"
        IN_PROGRESS = "In_Progress", "In Progress"
        COMPLETED = "Completed", "Completed"

    maintenance_id = models.AutoField(primary_key=True)
    asset = models.ForeignKey(
        Asset, on_delete=models.CASCADE, related_name="maintenance_logs"
    )
    service_location = models.ForeignKey(
        ServiceLocation,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="maintenance_logs",
    )
    issue_description = models.TextField()
    maintenance_date = models.DateField()
    completion_date = models.DateField(blank=True, null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    status = models.CharField(
        max_length=20,
        choices=MaintenanceStatus.choices,
        default=MaintenanceStatus.SCHEDULED,
    )

    class Meta:
        db_table = "MaintenanceLogs"
        verbose_name = "Maintenance Log"
        verbose_name_plural = "Maintenance Logs"
        ordering = ["-maintenance_date"]

    def __str__(self):
        return f"Maintenance #{self.maintenance_id} - {self.asset.asset_tag} ({self.status})"


class AuditLog(models.Model):
    class ActionChoices(models.TextChoices):
        CREATE = "CREATE", "Created"
        UPDATE = "UPDATE", "Updated"
        DELETE = "DELETE", "Deleted"
        ASSIGN = "ASSIGN", "Assigned Asset"
        RETURN = "RETURN", "Returned Asset"
        STATUS = "STATUS", "Status Changed"

    audit_id = models.BigAutoField(primary_key=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    actor_username = models.CharField(max_length=150, default="System")
    actor_role = models.CharField(max_length=30, default="Admin")
    action = models.CharField(
        max_length=20, choices=ActionChoices.choices, db_index=True
    )
    model_name = models.CharField(max_length=100, db_index=True)
    object_id = models.CharField(max_length=64, blank=True, default="")
    object_repr = models.CharField(max_length=255)
    description = models.TextField()
    changes = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "audit_logs"
        ordering = ["-timestamp"]

    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.actor_username} - {self.action} {self.model_name}"
