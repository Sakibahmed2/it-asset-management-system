import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import ProtectedError, Q, Sum, Count
from django.db import transaction
from django.utils import timezone
from datetime import timedelta, date
from functools import wraps
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.http import HttpResponse
from io import BytesIO
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from .models import (
    AssetTypeCategory,
    AssetType,
    ServiceLocation,
    Department,
    Employee,
    Asset,
    AssetAssignment,
    MaintenanceLog,
    AuditLog,
)
from .forms import (
    AssetTypeCategoryForm,
    AssetTypeForm,
    ServiceLocationForm,
    DepartmentForm,
    EmployeeForm,
    AssetForm,
    AssetAssignmentForm,
    MaintenanceLogForm,
    AssetReturnForm,
    AdminCreationForm,
)


@login_required
def dashboard(request):
    today = timezone.localdate()

    # 1. Top KPI summary metrics
    total_assets = Asset.objects.count()
    available_assets = Asset.objects.filter(
        status=Asset.StatusChoices.AVAILABLE
    ).count()
    assigned_assets = Asset.objects.filter(status=Asset.StatusChoices.ASSIGNED).count()
    in_repair_assets = Asset.objects.filter(
        status=Asset.StatusChoices.IN_REPAIR
    ).count()

    total_inventory_value = (
        Asset.objects.aggregate(total=Sum("purchase_cost"))["total"] or 0
    )
    total_maintenance_cost = (
        MaintenanceLog.objects.aggregate(total=Sum("cost"))["total"] or 0
    )
    active_employees_count = Employee.objects.filter(is_active=True).count()

    # 2. Chart 1 Data: Asset status distribution
    status_display_map = dict(Asset.StatusChoices.choices)
    status_qs = (
        Asset.objects.values("status")
        .annotate(count=Count("asset_id"))
        .order_by("status")
    )
    status_labels = [
        status_display_map.get(row["status"], row["status"]) for row in status_qs
    ]
    status_counts = [row["count"] for row in status_qs]

    # 3. Chart 2 Data: Assets by category
    category_qs = (
        AssetTypeCategory.objects.annotate(asset_count=Count("asset_types__assets"))
        .filter(asset_count__gt=0)
        .order_by("-asset_count")
    )
    category_labels = [cat.asset_type_category_name for cat in category_qs]
    category_counts = [cat.asset_count for cat in category_qs]

    # 4. Operational feeds
    recent_assignments = (
        AssetAssignment.objects.select_related(
            "asset", "employee", "employee__department"
        )
        .filter(returned_date__isnull=True)
        .order_by("-assigned_date")[:5]
    )
    open_maintenance = (
        MaintenanceLog.objects.select_related("asset", "service_location")
        .exclude(status=MaintenanceLog.MaintenanceStatus.COMPLETED)
        .order_by("maintenance_date")[:5]
    )
    expiring_warranties = (
        Asset.objects.select_related("asset_type")
        .filter(
            warranty_expire__isnull=False,
            warranty_expire__gte=today,
            warranty_expire__lte=today + timedelta(days=90),
        )
        .exclude(status__in=[Asset.StatusChoices.RETIRED, Asset.StatusChoices.LOST])
        .order_by("warranty_expire")[:5]
    )
    return render(
        request,
        "assets/dashboard.html",
        {
            "total_assets": total_assets,
            "available_assets": available_assets,
            "assigned_assets": assigned_assets,
            "in_repair_assets": in_repair_assets,
            "total_inventory_value": total_inventory_value,
            "total_maintenance_cost": total_maintenance_cost,
            "active_employees_count": active_employees_count,
            "status_labels_json": json.dumps(status_labels),
            "status_counts_json": json.dumps(status_counts),
            "category_labels_json": json.dumps(category_labels),
            "category_counts_json": json.dumps(category_counts),
            "recent_assignments": recent_assignments,
            "open_maintenance": open_maintenance,
            "expiring_warranties": expiring_warranties,
        },
    )


# ===== Helpers for CRUD ===== #
def _handle_master_form(
    request, form_class, instance, title, subtitle, back_url_name, success_msg
):
    form = form_class(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, success_msg)
        return redirect(back_url_name)

    return render(
        request,
        "assets/master_form.html",
        {
            "form": form,
            "title": title,
            "subtitle": subtitle,
            "back_url": back_url_name,
        },
    )


def _handle_master_delete(request, obj, obj_name, back_url_name):
    if request.method == "POST":
        try:
            obj.delete()
            messages.success(request, f"{obj_name} delete successfully")
        except ProtectedError:
            messages.error(
                request,
                f'Cannot delete "{obj}" because other records still depend on it.',
            )
        return redirect(back_url_name)

    return render(
        request,
        "assets/confirm_delete.html",
        {"object": obj, "object_type": obj_name, "back_url": back_url_name},
    )


# ==== Asset inventory ====
@login_required
def asset_list(request):
    assets = Asset.objects.select_related(
        "asset_type", "asset_type__category", "service_location"
    ).all()

    # Search & Filter parameters from GET
    search_query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "").strip()
    type_filter = request.GET.get("asset_type", "").strip()

    if search_query:
        assets = assets.filter(
            Q(asset_tag__icontains=search_query)
            | Q(serial_no__icontains=search_query)
            | Q(asset_name__icontains=search_query)
        )
    if status_filter:
        assets = assets.filter(status=status_filter)

    if type_filter:
        assets = assets.filter(asset_type_id=type_filter)

    asset_types = AssetType.objects.filter(is_active=True)

    page_obj, querystring = _paginate_queryset(request, assets, per_page=10)

    return render(
        request,
        "assets/asset_list.html",
        {
            "assets": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
            "asset_types": asset_types,
            "status_choices": Asset.StatusChoices.choices,
            "search_query": search_query,
            "status_filter": status_filter,
            "type_filter": type_filter,
        },
    )


@login_required
def asset_detail(request, pk):
    asset = get_object_or_404(
        Asset.objects.select_related(
            "asset_type", "asset_type__category", "service_location"
        ),
        pk=pk,
    )
    assignments = asset.assignments.select_related(
        "employee", "employee__department"
    ).all()
    maintenance_logs = asset.maintenance_logs.select_related("service_location").all()
    active_assignment = assignments.filter(returned_date__isnull=True).first()

    return render(
        request,
        "assets/asset_detail.html",
        {
            "asset": asset,
            "assignments": assignments,
            "maintenance_logs": maintenance_logs,
            "active_assignment": active_assignment,
        },
    )


@login_required
def asset_create(request):
    return _handle_master_form(
        request,
        AssetForm,
        None,
        "Register New Asset",
        "Add hardware or equipment into the company inventory.",
        "asset_list",
        "Asset registered successfully.",
    )


@login_required
def asset_edit(request, pk):
    obj = get_object_or_404(Asset, pk=pk)
    return _handle_master_form(
        request,
        AssetForm,
        obj,
        "Edit Asset",
        f"Updating hardware record: [{obj.asset_tag}] {obj.asset_name}",
        "asset_list",
        "Asset updated successfully.",
    )


@login_required
def asset_delete(request, pk):
    obj = get_object_or_404(Asset, pk=pk)
    return _handle_master_delete(request, obj, "Asset", "asset_list")


# ==== Categories and Asset Types ====
@login_required
def category_type_list(request):
    categories = AssetTypeCategory.objects.all()
    asset_types = AssetType.objects.select_related("category").all()

    return render(
        request,
        "assets/category_type_list.html",
        {"categories": categories, "asset_types": asset_types},
    )


@login_required
def category_create(request):
    return _handle_master_form(
        request,
        AssetTypeCategoryForm,
        None,
        "Add Asset Category",
        "Group hardware into high-level categories (e.g., Hardware, Networking).",
        "category_type_list",
        "Category created successfully.",
    )


@login_required
def category_edit(request, pk):
    obj = get_object_or_404(AssetTypeCategory, pk=pk)
    return _handle_master_form(
        request,
        AssetTypeCategoryForm,
        obj,
        "Edit Asset Category",
        f"Updating category: {obj.asset_type_category_name}",
        "category_type_list",
        "Category updated successfully.",
    )


@login_required
def category_delete(request, pk):
    obj = get_object_or_404(AssetTypeCategory, pk=pk)
    return _handle_master_delete(request, obj, "Category", "category_type_list")


@login_required
def asset_type_create(request):
    return _handle_master_form(
        request,
        AssetTypeForm,
        None,
        "Add Asset Type",
        "Define a specific hardware type (e.g., Laptop, Monitor, Router).",
        "category_type_list",
        "Asset type created successfully.",
    )


@login_required
def asset_type_edit(request, pk):
    obj = get_object_or_404(AssetType, pk=pk)
    return _handle_master_form(
        request,
        AssetTypeForm,
        obj,
        "Edit Asset Type",
        f"Updating type: {obj.asset_type_name}",
        "category_type_list",
        "Asset type updated successfully.",
    )


@login_required
def asset_type_delete(request, pk):
    obj = get_object_or_404(AssetType, pk=pk)
    return _handle_master_delete(request, obj, "Asset Type", "category_type_list")


# ==================== SERVICE LOCATIONS ====================
@login_required
def location_list(request):
    locations = ServiceLocation.objects.all()
    page_obj, querystring = _paginate_queryset(request, locations, per_page=10)
    return render(
        request,
        "assets/location_list.html",
        {
            "locations": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
        },
    )


@login_required
def location_create(request):
    return _handle_master_form(
        request,
        ServiceLocationForm,
        None,
        "Add Service Location",
        "Add an office branch, warehouse, or external repair vendor.",
        "location_list",
        "Service location added successfully.",
    )


@login_required
def location_edit(request, pk):
    obj = get_object_or_404(ServiceLocation, pk=pk)
    return _handle_master_form(
        request,
        ServiceLocationForm,
        obj,
        "Edit Service Location",
        f"Updating location: {obj.service_location_name}",
        "location_list",
        "Service location updated successfully.",
    )


@login_required
def location_delete(request, pk):
    obj = get_object_or_404(ServiceLocation, pk=pk)
    return _handle_master_delete(request, obj, "Service Location", "location_list")


# ==================== DEPARTMENTS ====================
@login_required
def department_list(request):
    departments = Department.objects.all()
    page_obj, querystring = _paginate_queryset(request, departments, per_page=10)
    return render(
        request,
        "assets/department_list.html",
        {
            "departments": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
        },
    )


@login_required
def department_create(request):
    return _handle_master_form(
        request,
        DepartmentForm,
        None,
        "Add Department",
        "Create an organizational unit (e.g., Engineering, Finance, HR).",
        "department_list",
        "Department created successfully.",
    )


@login_required
def department_edit(request, pk):
    obj = get_object_or_404(Department, pk=pk)
    return _handle_master_form(
        request,
        DepartmentForm,
        obj,
        "Edit Department",
        f"Updating department: {obj.department_name}",
        "department_list",
        "Department updated successfully.",
    )


@login_required
def department_delete(request, pk):
    obj = get_object_or_404(Department, pk=pk)
    return _handle_master_delete(request, obj, "Department", "department_list")


# ==================== EMPLOYEES ====================
@login_required
def employee_list(request):
    employees = Employee.objects.select_related("department").all()
    page_obj, querystring = _paginate_queryset(request, employees, per_page=10)
    return render(
        request,
        "assets/employee_list.html",
        {
            "employees": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
        },
    )


@login_required
def employee_create(request):
    return _handle_master_form(
        request,
        EmployeeForm,
        None,
        "Add Employee",
        "Register a staff member who can be assigned company hardware.",
        "employee_list",
        "Employee added successfully.",
    )


@login_required
def employee_edit(request, pk):
    obj = get_object_or_404(Employee, pk=pk)
    return _handle_master_form(
        request,
        EmployeeForm,
        obj,
        "Edit Employee",
        f"Updating profile for: {obj.full_name}",
        "employee_list",
        "Employee updated successfully.",
    )


@login_required
def employee_delete(request, pk):
    obj = get_object_or_404(Employee, pk=pk)
    return _handle_master_delete(request, obj, "Employee", "employee_list")


# ==== Asset Assignment ====


@login_required
def assignment_list(request):
    status_filter = request.GET.get("status", "active")
    assignments = AssetAssignment.objects.select_related(
        "asset", "asset__asset_type", "employee", "employee__department"
    ).all()

    if status_filter == "active":
        assignments = assignments.filter(returned_date__isnull=True)
    elif status_filter == "returned":
        assignments = assignments.filter(returned_date__isnull=False)

    page_obj, querystring = _paginate_queryset(request, assignments, per_page=10)

    return render(
        request,
        "assets/assignment_list.html",
        {
            "assignments": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
            "status_filter": status_filter,
        },
    )


@login_required
def assignment_create(request):
    form = AssetAssignmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            assignment = form.save()
            asset = assignment.asset
            asset.status = Asset.StatusChoices.ASSIGNED
            asset.save(update_fields=["status", "updated_at"])
        messages.success(
            request,
            f"Asset [{asset.asset_tag}] assigned to {assignment.employee.full_name}.",
        )
        return redirect("assignment_list")
    return render(
        request,
        "assets/master_form.html",
        {
            "form": form,
            "title": "Check-Out Asset to Employee",
            "subtitle": "Select an available asset and assign custody to an active staff member.",
            "back_url": "assignment_list",
        },
    )


@login_required
def assignment_return(request, pk):
    assignment = get_object_or_404(
        AssetAssignment.objects.select_related("asset", "employee"), pk=pk
    )

    if assignment.returned_date is not None:
        messages.warning(request, "This asset has already been returned.")
        return redirect("assignment_list")

    form = AssetReturnForm(request.POST or None, instance=assignment)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            returned_assignment = form.save(commit=False)
            returned_assignment.returned_date = timezone.now()
            returned_assignment.save()

            asset = returned_assignment.asset
            asset.status = form.cleaned_data["asset_status_after_return"]
            asset.save(update_fields=["status", "updated_at"])

        messages.success(
            request,
            f"Asset [{asset.asset_tag}] checked in and marked as {asset.get_status_display()}.",
        )
        return redirect("assignment_list")

    return render(
        request,
        "assets/master_form.html",
        {
            "form": form,
            "title": f"Check-In / Return [{assignment.asset.asset_tag}]",
            "subtitle": f"Returning {assignment.asset.asset_name} from {assignment.employee.full_name}.",
            "back_url": "assignment_list",
        },
    )


# ==== Maintenance & Repairs ====


def _sync_asset_maintenance_status(log):
    """Automatically keeps Asset.status in sync with MaintenanceLog status."""

    asset = log.asset
    if log.status in [
        MaintenanceLog.MaintenanceStatus.SCHEDULED,
        MaintenanceLog.MaintenanceStatus.IN_PROGRESS,
    ]:
        if asset.status != Asset.StatusChoices.IN_REPAIR:
            asset.status = Asset.StatusChoices.IN_REPAIR
            asset.save(update_fields=["status", "updated_at"])
    elif log.status == MaintenanceLog.MaintenanceStatus.COMPLETED:
        if asset.status == Asset.StatusChoices.IN_REPAIR:
            asset.status = Asset.StatusChoices.AVAILABLE
            asset.save(update_fields=["status", "updated_at"])


@login_required
def maintenance_list(request):
    status_filter = request.GET.get("status", "").strip()
    logs = MaintenanceLog.objects.select_related("asset", "service_location").all()

    if status_filter:
        logs = logs.filter(status=status_filter)

    page_obj, querystring = _paginate_queryset(request, logs, per_page=10)

    return render(
        request,
        "assets/maintenance_list.html",
        {
            "logs": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
            "status_choices": MaintenanceLog.MaintenanceStatus.choices,
            "status_filter": status_filter,
        },
    )


@login_required
def maintenance_create(request):
    form = MaintenanceLogForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            log = form.save()
            _sync_asset_maintenance_status(log)

        messages.success(
            request, f"Maintenance ticket logged for [{log.asset.asset_tag}]."
        )
        return redirect("maintenance_list")

    return render(
        request,
        "assets/master_form.html",
        {
            "form": form,
            "title": "Log Maintenance / Repair Ticket",
            "subtitle": "Record hardware issues, repair vendor details, and service costs.",
            "back_url": "maintenance_list",
        },
    )


@login_required
def maintenance_edit(request, pk):
    log = get_object_or_404(MaintenanceLog, pk=pk)
    form = MaintenanceLogForm(request.POST or None, instance=log)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            updated_log = form.save()
            _sync_asset_maintenance_status(updated_log)

        messages.success(
            request, f"Maintenance ticket #{updated_log.maintenance_id} updated."
        )
        return redirect("maintenance_list")

    return render(
        request,
        "assets/master_form.html",
        {
            "form": form,
            "title": f"Update Maintenance Ticket #{log.maintenance_id}",
            "subtitle": f"Asset: [{log.asset.asset_tag}] {log.asset.asset_name}",
            "back_url": "maintenance_list",
        },
    )


@login_required
def maintenance_complete(request, pk):
    log = get_object_or_404(MaintenanceLog.objects.select_related("asset"), pk=pk)
    if request.method == "POST":
        with transaction.atomic():
            log.status = MaintenanceLog.MaintenanceStatus.COMPLETED
            if not log.completion_date:
                log.completion_date = timezone.localdate()
            log.save()
            _sync_asset_maintenance_status(log)

        messages.success(
            request,
            f"Maintenance #{log.maintenance_id} completed. [{log.asset.asset_tag}] is now Available.",
        )
    return redirect("maintenance_list")


# ==== Super admin: Manage admin ====
def superadmin_required(view_func):
    """Allows access only to logged-in Super Admins (is_superuser=True)."""

    @wraps(view_func)
    @login_required
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_superuser:
            messages.error(
                request, "Access denied only super admin can manage admin accounts."
            )
            return redirect("dashboard")
        return view_func(request, *args, **kwargs)

    return _wrapped_view


@superadmin_required
def admin_list(request):
    admins = User.objects.all().order_by("-is_superuser", "username")
    page_obj, querystring = _paginate_queryset(request, admins, per_page=10)
    return render(
        request,
        "assets/admin_list.html",
        {
            "admins": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
        },
    )


@superadmin_required
def admin_create(request):
    form = AdminCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        new_admin = form.save()
        messages.success(
            request, f'Admin account "{new_admin.username}" created successfully.'
        )
        return redirect("admin_list")

    return render(
        request,
        "assets/master_form.html",
        {
            "form": form,
            "title": "Create New Admin Account",
            "subtitle": "Admins can manage all assets, assignments, and maintenance, but cannot create other admins.",
            "back_url": "admin_list",
        },
    )


@superadmin_required
def admin_toggle_active(request, id):
    admin_user = get_object_or_404(User, pk=id, is_superuser=False)
    if request.method == "POST":
        admin_user.is_active = not admin_user.is_active
        admin_user.save()
        status = "activated" if admin_user.is_active else "deactivated"
        messages.success(
            request, f"Admin account '{admin_user.username}' has been {status}."
        )
    return redirect("admin_list")


# ==== Pagination ====
def _paginate_queryset(request, queryset, per_page=10):
    """Paginates any queryset and preserves existing GET search/filter query params."""
    paginator = Paginator(queryset, per_page)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    # Preserve active search/filter query params across page clicks
    query_params = request.GET.copy()
    query_params.pop("page", None)
    querystring = query_params.urlencode()

    return page_obj, querystring


# ==== Reports ====
@login_required
def reports_dashboard(request):
    today = date.today()

    # Filter parameters
    active_tab = request.GET.get("tab", "inventory")
    status_filter = request.GET.get("status", "")
    category_filter = request.GET.get("category", "")
    department_filter = request.GET.get("department", "")
    date_from = request.GET.get("date_from", "")
    date_to = request.GET.get("date_to", "")

    # 1. Executive KPIs
    total_assets = Asset.objects.count()
    total_valuation = Asset.objects.aggregate(total=Sum("purchase_cost"))["total"] or 0
    total_repair_cost = (
        MaintenanceLog.objects.aggregate(total=Sum("cost"))["total"] or 0
    )
    active_custody_count = AssetAssignment.objects.filter(
        returned_date__isnull=True
    ).count()
    expiring_soon_count = Asset.objects.filter(
        warranty_expire__isnull=False,
        warranty_expire__gte=today,
        warranty_expire__lte=today + timedelta(days=30),
    ).count()

    # 2. Inventory Report Query (always defined at top level)
    assets_qs = Asset.objects.select_related(
        "asset_type__category", "service_location"
    ).all()
    if status_filter and active_tab == "inventory":
        assets_qs = assets_qs.filter(status=status_filter)
    if category_filter:
        assets_qs = assets_qs.filter(asset_type__category_id=category_filter)

    # 3. Custody / Assignment Report Query (always defined at top level)
    assignments_qs = AssetAssignment.objects.select_related(
        "asset", "employee__department"
    ).all()
    if department_filter:
        assignments_qs = assignments_qs.filter(
            employee__department_id=department_filter
        )
    if status_filter == "active" and active_tab == "custody":
        assignments_qs = assignments_qs.filter(returned_date__isnull=True)
    elif status_filter == "returned" and active_tab == "custody":
        assignments_qs = assignments_qs.filter(returned_date__isnull=False)

    # 4. Maintenance & Spend Report Query (always defined at top level)
    maintenance_qs = MaintenanceLog.objects.select_related(
        "asset", "service_location"
    ).all()
    if status_filter and active_tab == "maintenance":
        maintenance_qs = maintenance_qs.filter(status=status_filter)
    if date_from:
        maintenance_qs = maintenance_qs.filter(maintenance_date__gte=date_from)
    if date_to:
        maintenance_qs = maintenance_qs.filter(maintenance_date__lte=date_to)

    # 5. Department Valuation Breakdown
    dept_summary = Department.objects.annotate(
        employee_count=Count("employees", distinct=True),
        active_assets=Count(
            "employees__assignments",
            filter=Q(employees__assignments__returned_date__isnull=True),
            distinct=True,
        ),
        assigned_value=Sum(
            "employees__assignments__asset__purchase_cost",
            filter=Q(employees__assignments__returned_date__isnull=True),
        ),
    ).order_by("-active_assets")

    context = {
        "active_tab": active_tab,
        "status_filter": status_filter,
        "category_filter": category_filter,
        "department_filter": department_filter,
        "date_from": date_from,
        "date_to": date_to,
        "total_assets": total_assets,
        "total_valuation": total_valuation,
        "total_repair_cost": total_repair_cost,
        "active_custody_count": active_custody_count,
        "expiring_soon_count": expiring_soon_count,
        "assets_report": assets_qs[:50],
        "assets_total_count": assets_qs.count(),
        "assignments_report": assignments_qs[:50],
        "assignments_total_count": assignments_qs.count(),
        "maintenance_report": maintenance_qs[:50],
        "maintenance_total_count": maintenance_qs.count(),
        "filtered_repair_sum": maintenance_qs.aggregate(total=Sum("cost"))["total"]
        or 0,
        "dept_summary": dept_summary,
        "categories": AssetTypeCategory.objects.filter(is_active=True),
        "departments": Department.objects.all(),
        "asset_statuses": Asset.StatusChoices.choices,
        "maintenance_statuses": MaintenanceLog.MaintenanceStatus.choices,
    }
    return render(request, "assets/reports.html", context)


def _build_styled_workbook(
    title, subtitle, headers, rows, currency_cols=None, total_row=None
):
    """Creates a professionally styled Excel workbook ready for Excel & Google Sheets."""
    currency_cols = currency_cols or []
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = title[:31]  # Excel sheet tab limit is 31 chars

    # Palette (Deep Slate / Indigo Enterprise Theme)
    title_fill = PatternFill(
        start_color="1E293B", end_color="1E293B", fill_type="solid"
    )
    subtitle_fill = PatternFill(
        start_color="F1F5F9", end_color="F1F5F9", fill_type="solid"
    )
    header_fill = PatternFill(
        start_color="2563EB", end_color="2563EB", fill_type="solid"
    )
    zebra_fill = PatternFill(
        start_color="F8FAFC", end_color="F8FAFC", fill_type="solid"
    )
    total_fill = PatternFill(
        start_color="EFF6FF", end_color="EFF6FF", fill_type="solid"
    )

    title_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    subtitle_font = Font(name="Calibri", size=10, italic=True, color="475569")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    body_font = Font(name="Calibri", size=10, color="0F172A")
    total_font = Font(name="Calibri", size=11, bold=True, color="1E3A8A")

    thin_side = Side(style="thin", color="CBD5E1")
    border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

    num_cols = len(headers)
    last_col_letter = get_column_letter(num_cols)

    # Row 1: Report Title Banner
    ws.merge_cells(f"A1:{last_col_letter}1")
    ws["A1"] = title
    ws["A1"].font = title_font
    ws["A1"].fill = title_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30

    # Row 2: Filter & Timestamp Metadata
    ws.merge_cells(f"A2:{last_col_letter}2")
    ws["A2"] = subtitle
    ws["A2"].font = subtitle_font
    ws["A2"].fill = subtitle_fill
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    # Row 4: Table Headers
    header_row_idx = 4
    ws.row_dimensions[header_row_idx].height = 24
    for col_idx, header_text in enumerate(headers, start=1):
        cell = ws.cell(row=header_row_idx, column=col_idx, value=header_text)
        cell.font = header_font
        cell.fill = header_fill
        cell.border = border
        cell.alignment = Alignment(
            horizontal="right" if col_idx in currency_cols else "left",
            vertical="center",
        )

    # Rows 5+: Data Rows
    for r_offset, row_data in enumerate(rows):
        row_idx = header_row_idx + 1 + r_offset
        ws.row_dimensions[row_idx].height = 20
        is_even = r_offset % 2 == 1
        for col_idx, val in enumerate(row_data, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=val)
            cell.font = body_font
            cell.border = border
            if is_even:
                cell.fill = zebra_fill
            if col_idx in currency_cols:
                cell.number_format = "#,##0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    # Optional Summary Total Row
    if total_row:
        total_row_idx = header_row_idx + 1 + len(rows)
        ws.row_dimensions[total_row_idx].height = 24
        for col_idx, val in enumerate(total_row, start=1):
            cell = ws.cell(row=total_row_idx, column=col_idx, value=val)
            cell.font = total_font
            cell.fill = total_fill
            cell.border = border
            if col_idx in currency_cols:
                cell.number_format = "#,##0.00"
                cell.alignment = Alignment(horizontal="right", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")

    # Auto-fit column widths with padding & freeze headers
    for col_idx in range(1, num_cols + 1):
        col_letter = get_column_letter(col_idx)
        max_len = len(str(headers[col_idx - 1]))
        for row_idx in range(header_row_idx + 1, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                max_len = max(max_len, len(str(val)))
        ws.column_dimensions[col_letter].width = min(max_len + 5, 42)

    ws.freeze_panes = f"A{header_row_idx + 1}"
    ws.views.sheetView[0].showGridLines = True

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer


@login_required
def export_report_csv(request, report_type):
    timestamp = timezone.now().strftime("%Y%m%d_%H%M")
    generated_label = timezone.now().strftime("%B %d, %Y at %I:%M %p")

    if report_type == "inventory":
        headers = [
            "Asset Tag",
            "Serial No",
            "Asset Name",
            "Category",
            "Asset Type",
            "Location",
            "Status",
            "Purchase Date",
            "Purchase Cost (BDT)",
            "Warranty Expire",
        ]
        qs = Asset.objects.select_related(
            "asset_type__category", "service_location"
        ).all()
        status_filter = request.GET.get("status", "")
        category_filter = request.GET.get("category", "")
        if status_filter:
            qs = qs.filter(status=status_filter)
        if category_filter:
            qs = qs.filter(asset_type__category_id=category_filter)

        rows = []
        total_cost = 0
        for a in qs:
            cost = float(a.purchase_cost or 0)
            total_cost += cost
            rows.append(
                [
                    a.asset_tag,
                    a.serial_no,
                    a.asset_name,
                    a.asset_type.category.asset_type_category_name,
                    a.asset_type.asset_type_name,
                    (
                        a.service_location.service_location_name
                        if a.service_location
                        else "Unassigned"
                    ),
                    a.get_status_display(),
                    a.purchase_date.strftime("%Y-%m-%d") if a.purchase_date else "",
                    cost,
                    a.warranty_expire.strftime("%Y-%m-%d") if a.warranty_expire else "",
                ]
            )
        total_row = [
            "TOTAL",
            f"{len(rows)} Assets",
            "",
            "",
            "",
            "",
            "",
            "",
            total_cost,
            "",
        ]
        buffer = _build_styled_workbook(
            "Asset Inventory Report",
            f"Generated on {generated_label} | Filter Status: {status_filter or 'All'}",
            headers,
            rows,
            currency_cols=[9],
            total_row=total_row,
        )

    elif report_type == "custody":
        headers = [
            "ID",
            "Asset Tag",
            "Asset Name",
            "Employee",
            "Email",
            "Department",
            "Assigned Date",
            "Expected Return",
            "Return Status",
            "Condition Out",
            "Condition In",
        ]
        qs = AssetAssignment.objects.select_related(
            "asset", "employee__department"
        ).all()
        department_filter = request.GET.get("department", "")
        status_filter = request.GET.get("status", "")
        if department_filter:
            qs = qs.filter(employee__department_id=department_filter)
        if status_filter == "active":
            qs = qs.filter(returned_date__isnull=True)
        elif status_filter == "returned":
            qs = qs.filter(returned_date__isnull=False)

        rows = [
            [
                item.assignment_id,
                item.asset.asset_tag,
                item.asset.asset_name,
                item.employee.full_name,
                item.employee.email,
                item.employee.department.department_name,
                item.assigned_date.strftime("%Y-%m-%d"),
                (
                    item.expected_return_date.strftime("%Y-%m-%d")
                    if item.expected_return_date
                    else ""
                ),
                (
                    item.returned_date.strftime("%Y-%m-%d")
                    if item.returned_date
                    else "Active Custody"
                ),
                item.condition_on_assign or "",
                item.condition_on_return or "",
            ]
            for item in qs
        ]
        buffer = _build_styled_workbook(
            "Custody & Assignment Audit Report",
            f"Generated on {generated_label} | Records: {len(rows)}",
            headers,
            rows,
        )

    elif report_type == "maintenance":
        headers = [
            "Ticket #",
            "Asset Tag",
            "Asset Name",
            "Service Vendor / Location",
            "Issue Description",
            "Maintenance Date",
            "Completion Date",
            "Repair Cost (BDT)",
            "Status",
        ]
        qs = MaintenanceLog.objects.select_related("asset", "service_location").all()
        status_filter = request.GET.get("status", "")
        date_from = request.GET.get("date_from", "")
        date_to = request.GET.get("date_to", "")
        if status_filter:
            qs = qs.filter(status=status_filter)
        if date_from:
            qs = qs.filter(maintenance_date__gte=date_from)
        if date_to:
            qs = qs.filter(maintenance_date__lte=date_to)

        rows = []
        total_spend = 0
        for log in qs:
            cost = float(log.cost or 0)
            total_spend += cost
            rows.append(
                [
                    log.maintenance_id,
                    log.asset.asset_tag,
                    log.asset.asset_name,
                    (
                        log.service_location.service_location_name
                        if log.service_location
                        else "Internal"
                    ),
                    log.issue_description,
                    log.maintenance_date.strftime("%Y-%m-%d"),
                    (
                        log.completion_date.strftime("%Y-%m-%d")
                        if log.completion_date
                        else "Open"
                    ),
                    cost,
                    log.get_status_display(),
                ]
            )
        total_row = [
            "TOTAL",
            f"{len(rows)} Tickets",
            "",
            "",
            "",
            "",
            "",
            total_spend,
            "",
        ]
        buffer = _build_styled_workbook(
            "Maintenance & Repair Spend Report",
            f"Generated on {generated_label} | Status: {status_filter or 'All'}",
            headers,
            rows,
            currency_cols=[8],
            total_row=total_row,
        )

    else:  # departments
        headers = [
            "Department Name",
            "Total Employees",
            "Active Assigned Assets",
            "Total Assigned Value (BDT)",
        ]
        depts = Department.objects.annotate(
            employee_count=Count("employees", distinct=True),
            active_assets=Count(
                "employees__assignments",
                filter=Q(employees__assignments__returned_date__isnull=True),
                distinct=True,
            ),
            assigned_value=Sum(
                "employees__assignments__asset__purchase_cost",
                filter=Q(employees__assignments__returned_date__isnull=True),
            ),
        ).order_by("-active_assets")

        rows = []
        sum_staff, sum_assets, sum_val = 0, 0, 0
        for d in depts:
            val = float(d.assigned_value or 0)
            sum_staff += d.employee_count
            sum_assets += d.active_assets
            sum_val += val
            rows.append([d.department_name, d.employee_count, d.active_assets, val])
        total_row = ["TOTAL", sum_staff, sum_assets, sum_val]
        buffer = _build_styled_workbook(
            "Department Asset Valuation Summary",
            f"Generated on {generated_label}",
            headers,
            rows,
            currency_cols=[4],
            total_row=total_row,
        )

    response = HttpResponse(
        buffer.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = (
        f'attachment; filename="{report_type}_report_{timestamp}.xlsx"'
    )
    return response


# ==== Audit logs ====
@login_required
@superadmin_required
def audit_log_list(request):
    logs_qs = AuditLog.objects.select_related("actor").all()

    # Filters
    search_query = request.GET.get("q", "").strip()
    actor_filter = request.GET.get("actor", "")
    action_filter = request.GET.get("action", "")
    model_filter = request.GET.get("model", "")
    date_from = request.GET.get("date_from", "")
    date_to = request.GET.get("date_to", "")

    if search_query:
        logs_qs = logs_qs.filter(
            Q(description__icontains=search_query)
            | Q(object_repr__icontains=search_query)
            | Q(actor_username__icontains=search_query)
        )
    if actor_filter:
        logs_qs = logs_qs.filter(actor_username=actor_filter)
    if action_filter:
        logs_qs = logs_qs.filter(action=action_filter)
    if model_filter:
        logs_qs = logs_qs.filter(model_name=model_filter)
    if date_from:
        logs_qs = logs_qs.filter(timestamp__date__gte=date_from)
    if date_to:
        logs_qs = logs_qs.filter(timestamp__date__lte=date_to)

    paginator = Paginator(logs_qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    actors = (
        AuditLog.objects.values_list("actor_username", flat=True)
        .distinct()
        .order_by("actor_username")
    )
    models_list = (
        AuditLog.objects.values_list("model_name", flat=True)
        .distinct()
        .order_by("model_name")
    )

    context = {
        "page_obj": page_obj,
        "total_events": logs_qs.count(),
        "search_query": search_query,
        "actor_filter": actor_filter,
        "action_filter": action_filter,
        "model_filter": model_filter,
        "date_from": date_from,
        "date_to": date_to,
        "actors": actors,
        "models_list": models_list,
        "action_choices": AuditLog.ActionChoices.choices,
    }
    return render(request, "assets/audit_logs.html", context)
