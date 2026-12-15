from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    # Categories & Asset Types
    path("setup/categories/", views.category_type_list, name="category_type_list"),
    path("setup/categories/new/", views.category_create, name="category_create"),
    path("setup/categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path(
        "setup/categories/<int:pk>/delete/",
        views.category_delete,
        name="category_delete",
    ),
    path("setup/types/new/", views.asset_type_create, name="asset_type_create"),
    path("setup/types/<int:pk>/edit/", views.asset_type_edit, name="asset_type_edit"),
    path(
        "setup/types/<int:pk>/delete/",
        views.asset_type_delete,
        name="asset_type_delete",
    ),
    # Service Locations
    path("setup/locations/", views.location_list, name="location_list"),
    path("setup/locations/new/", views.location_create, name="location_create"),
    path("setup/locations/<int:pk>/edit/", views.location_edit, name="location_edit"),
    path(
        "setup/locations/<int:pk>/delete/",
        views.location_delete,
        name="location_delete",
    ),
    # Departments
    path("organization/departments/", views.department_list, name="department_list"),
    path(
        "organization/departments/new/",
        views.department_create,
        name="department_create",
    ),
    path(
        "organization/departments/<int:pk>/edit/",
        views.department_edit,
        name="department_edit",
    ),
    path(
        "organization/departments/<int:pk>/delete/",
        views.department_delete,
        name="department_delete",
    ),
    # Employees
    path("organization/employees/", views.employee_list, name="employee_list"),
    path("organization/employees/new/", views.employee_create, name="employee_create"),
    path(
        "organization/employees/<int:pk>/edit/",
        views.employee_edit,
        name="employee_edit",
    ),
    path(
        "organization/employees/<int:pk>/delete/",
        views.employee_delete,
        name="employee_delete",
    ),
    # Assets Inventory
    path("assets/", views.asset_list, name="asset_list"),
    path("assets/new", views.asset_create, name="asset_create"),
    path("assets/<int:pk>/", views.asset_detail, name="asset_detail"),
    path("assets/<int:pk>/edit/", views.asset_edit, name="asset_edit"),
    path("assets/<int:pk>/delete/", views.asset_delete, name="asset_delete"),
    # Asset Assignments
    path("assignments/", views.assignment_list, name="assignment_list"),
    path("assignments/new", views.assignment_create, name="assignment_create"),
    path(
        "assignments/<int:pk>/return", views.assignment_return, name="assignment_return"
    ),
    # Maintenance Logs
    path("maintenance/", views.maintenance_list, name="maintenance_list"),
    path("maintenance/new", views.maintenance_create, name="maintenance_create"),
    path("maintenance/<int:pk>/edit/", views.maintenance_edit, name="maintenance_edit"),
    path(
        "maintenance/<int:pk>/complete/",
        views.maintenance_complete,
        name="maintenance_complete",
    ),
    # Super admin : Manage admin
    path("admins/", views.admin_list, name="admin_list"),
    path("admins/new/", views.admin_create, name="admin_create"),
    path(
        "admins/<int:id>/toggle", views.admin_toggle_active, name="admin_toggle_active"
    ),
    # Reports & CSV Exports
    path("reports/", views.reports_dashboard, name="reports_dashboard"),
    path(
        "reports/export/<str:report_type>/",
        views.export_report_csv,
        name="export_report_csv",
    ),
    # Audit logs
    path("audit-logs/", views.audit_log_list, name="audit_log_list"),
]
