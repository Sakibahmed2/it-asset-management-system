from django import forms
from .models import (
    AssetTypeCategory,
    AssetType,
    ServiceLocation,
    Department,
    Employee,
)


class ThemeFormMixin:
    """Automatically applies theme.css classes to all form fields."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.field.values():
            if isinstance(field.widget, forms.CheckboxInput()):
                field.widget.attrs.update(
                    {
                        "class": "w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-600"
                    }
                )
            else:
                field.widget.attrs.update({"class": "form-input"})


class AssetTypeCategoryForm(ThemeFormMixin, forms.ModelForm):
    class Meta:
        model = "AssetTypeCategory"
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
