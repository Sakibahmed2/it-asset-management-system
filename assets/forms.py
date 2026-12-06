from django import forms
from django.contrib.auth.models import User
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


class ThemeFormMixin:
    """Automatically applies theme.css classes to all form fields."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs.update(
                    {
                        "class": "w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600"
                    }
                )
            else:
                field.widget.attrs.update({"class": "form-input"})


class AssetForm(ThemeFormMixin, forms.ModelForm):
    class Meta:
        model = Asset
        fields = [
            "asset_tag",
            "serial_no",
            "asset_name",
            "asset_type",
            "service_location",
            "purchase_date",
            "purchase_cost",
            "warranty_expire",
            "status",
            "note",
        ]
        labels = {
            "asset_tag": "Asset Tag (e.g., AST-001)",
            "serial_no": "Serial Number",
            "asset_name": "Asset Name / Model",
            "asset_type": "Asset Type",
            "service_location": "Storage / Base Location",
            "purchase_date": "Purchase Date",
            "purchase_cost": "Purchase Cost",
            "warranty_expire": "Warranty Expiry Date",
            "status": "Current Status",
            "note": "Notes / Specifications",
        }
        widgets = {
            "purchase_date": forms.DateInput(attrs={"type": "date"}),
            "warranty_expire": forms.DateInput(attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.fields["asset_type"].queryset = AssetType.objects.filter(
                is_active=True
            ).select_related("category")
            self.fields["service_location"].queryset = ServiceLocation.objects.filter(
                is_active=True
            )


class AssetTypeCategoryForm(ThemeFormMixin, forms.ModelForm):
    class Meta:
        model = AssetTypeCategory
        fields = ["asset_type_category_name", "is_active"]
        labels = {
            "asset_type_category_name": "Category Name",
            "is_active": "Active Status",
        }


class AssetTypeForm(ThemeFormMixin, forms.ModelForm):
    class Meta:
        model = AssetType
        fields = ["category", "asset_type_name", "is_active"]
        labels = {
            "category": "Parent Category",
            "asset_type_name": "Asset Type Name",
            "is_active": "Active Status",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = AssetTypeCategory.objects.filter(
            is_active=True
        )


class ServiceLocationForm(ThemeFormMixin, forms.ModelForm):
    class Meta:
        model = ServiceLocation
        fields = [
            "service_location_name",
            "address",
            "phone_number",
            "email",
            "is_active",
        ]
        labels = {
            "service_location_name": "Location / Vendor Name",
            "phone_number": "Phone Number",
            "is_active": "Active Status",
        }


class DepartmentForm(ThemeFormMixin, forms.ModelForm):
    class Meta:
        model = Department
        fields = ["department_name"]
        labels = {
            "department_name": "Department Name",
        }


class EmployeeForm(ThemeFormMixin, forms.ModelForm):
    class Meta:
        model = Employee
        fields = ["full_name", "email", "department", "job_title", "is_active"]
        labels = {
            "full_name": "Full Name",
            "email": "Work Email",
            "department": "Department",
            "job_title": "Job Title",
            "is_active": "Active Employee",
        }


class AssetAssignmentForm(ThemeFormMixin, forms.ModelForm):
    class Meta:
        model = AssetAssignment
        fields = [
            "asset",
            "employee",
            "expected_return_date",
            "condition_on_assign",
        ]
        labels = {
            "asset": "Select Available Asset",
            "employee": "Assign To Employee",
            "expected_return_date": "Expected Return Date (Optional)",
            "condition_on_assign": "Condition Upon Handover",
        }
        widgets = {
            "expected_return_date": forms.DateInput(attrs={"type": "date"}),
            "condition_on_assign": forms.TextInput(
                attrs={"placeholder": "e.g., Good - Charger & bag included"}
            ),
        }

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.fields["asset"].queryset = Asset.objects.filter(
                status=Asset.StatusChoices.AVAILABLE
            )

            self.fields["employee"].queryset = Employee.objects.filter(
                is_active=True
            ).select_related("department")


class AssetReturnForm(ThemeFormMixin, forms.ModelForm):
    POST_RETURN_STATUS_CHOICE = [
        (Asset.StatusChoices.AVAILABLE, "Available (Ready for re-assignment)"),
        (Asset.StatusChoices.DAMAGED, "Damaged (Needs inspection/repair)"),
        (Asset.StatusChoices.IN_REPAIR, "In Repair (Send directly to maintenance)"),
    ]
    asset_status_after_return = forms.ChoiceField(
        choices=POST_RETURN_STATUS_CHOICE,
        initial=Asset.StatusChoices.AVAILABLE,
        label="Update Asset Status To",
    )

    class Meta:
        model = AssetAssignment
        fields = ["condition_on_return"]
        labels = {
            "condition_on_return": "Condition Upon Return",
        }
        widgets = {
            "condition_on_return": forms.TextInput(
                attrs={"placeholder": "e.g., Good - Minor scratches on lid"}
            ),
        }


class MaintenanceLogForm(ThemeFormMixin, forms.ModelForm):
    class Meta:
        model = MaintenanceLog
        fields = [
            "asset",
            "service_location",
            "maintenance_date",
            "completion_date",
            "cost",
            "status",
            "issue_description",
        ]
        labels = {
            "asset": "Hardware / Asset",
            "service_location": "Repair Vendor / Service Center",
            "maintenance_date": "Reported / Maintenance Date",
            "completion_date": "Completion Date (Optional)",
            "cost": "Repair Cost",
            "status": "Ticket Status",
            "issue_description": "Issue Description & Work Notes",
        }
        widgets = {
            "maintenance_date": forms.DateInput(attrs={"type": "date"}),
            "completion_date": forms.DateInput(attrs={"type": "date"}),
            "issue_description": forms.Textarea(attrs={"rows": 3}),
        }

        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.fields["asset"].queryset = Asset.objects.exclude(
                status__in=[Asset.StatusChoices.RETIRED, Asset.StatusChoices.LOST]
            )
            self.fields["service_location"].queryset = ServiceLocation.objects.filter(
                is_active=True
            )


# ==== Admin creation form ====
class AdminCreationForm(ThemeFormMixin, forms.ModelForm):
    password = forms.CharField(
        label="password",
        widget=forms.PasswordInput(attrs={"placeholder": "Create a strong password"}),
    )
    confirm_password = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={"placeholder": "Re-enter password"}),
    )

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email"]
        labels = {
            "username": "Login Username",
            "first_name": "First Name",
            "last_name": "Last Name",
            "email": "Email Address",
        }

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            self.add_error("confirm_password", 'Password do not match')
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        user.is_staff  = True
        user.is_superuser = False
        if commit:
            user.save()
        return user

