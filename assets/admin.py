from django.contrib import admin
from .models import (
    AssetTypeCategory,
    AssetType,
    ServiceLocation,
    Department,
    Employee,
    Asset,
    AssetAssignment,
    MaintenanceLog,
)


@admin.register(AssetTypeCategory)
class AssetTypeCategoryAdmin(admin.ModelAdmin):
    list_display = (
        "asset_type_category_id",
        "asset_type_category_name",
        "is_active",
        "created_at",
    )
    list_filter = ("is_active",)
    search_fields = ("asset_type_category_name",)


@admin.register(AssetType)
class AssetTypeAdmin(admin.ModelAdmin):
    list_display = (
        "asset_type_id",
        "asset_type_name",
        "category",
        "is_active",
        "created_at",
    )
    list_filter = ("category", "is_active")
    search_fields = ("asset_type_name",)


@admin.register(ServiceLocation)
class ServiceLocationAdmin(admin.ModelAdmin):
    list_display = (
        "service_location_id",
        "service_location_name",
        "phone_number",
        "email",
        "is_active",
    )
    list_filter = ("is_active",)
    search_fields = ("service_location_name", "address", "phone_number")


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("department_id", "department_name", "created_at")
    search_fields = ("department_name",)


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    list_display = (
        "employee_id",
        "full_name",
        "email",
        "department",
        "job_title",
        "is_active",
    )
    list_filter = ("department", "is_active")
    search_fields = ("full_name", "email", "job_title")


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = (
        "asset_tag",
        "asset_name",
        "asset_type",
        "service_location",
        "status",
        "purchase_cost",
        "warranty_expire",
    )
    list_filter = ("status", "asset_type", "service_location")
    search_fields = ("asset_tag", "serial_no", "asset_name")


@admin.register(AssetAssignment)
class AssetAssignmentAdmin(admin.ModelAdmin):
    list_display = (
        "assignment_id",
        "asset",
        "employee",
        "assigned_date",
        "expected_return_date",
        "returned_date",
    )
    list_filter = ("assigned_date", "returned_date")
    search_fields = ("asset__asset_tag", "asset__asset_name", "employee__full_name")


@admin.register(MaintenanceLog)
class MaintenanceLogAdmin(admin.ModelAdmin):
    list_display = (
        "maintenance_id",
        "asset",
        "service_location",
        "maintenance_date",
        "completion_date",
        "cost",
        "status",
    )
    list_filter = ("status", "maintenance_date")
    search_fields = ("asset__asset_tag", "asset__asset_name", "issue_description")
