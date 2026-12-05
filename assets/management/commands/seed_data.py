import random
from datetime import date, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from assets.models import (
    AssetTypeCategory,
    AssetType,
    ServiceLocation,
    Department,
    Employee,
    Asset,
    AssetAssignment,
    MaintenanceLog,
)


class Command(BaseCommand):
    help = "Seeds the database with at least 10 realistic records per table."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Seeding database...")

        # 1. AssetTypeCategory (10 records)
        category_names = [
            "Computing & Laptops",
            "Monitors & Displays",
            "Networking Equipment",
            "Peripherals & Accessories",
            "Mobile & Tablets",
            "Servers & Storage",
            "Audio & Video Conferencing",
            "Printers & Scanners",
            "Power & UPS Systems",
            "Security & Access Hardware",
        ]
        categories = []
        for name in category_names:
            cat, _ = AssetTypeCategory.objects.get_or_create(
                asset_type_category_name=name,
                defaults={"is_active": True},
            )
            categories.append(cat)

        # 2. AssetType (12 records)
        asset_types_data = [
            (categories[0], "Developer Laptop"),
            (categories[0], "Business Ultrabook"),
            (categories[0], "Desktop Workstation"),
            (categories[1], "27-inch 4K Monitor"),
            (categories[1], "24-inch IPS Monitor"),
            (categories[2], "Enterprise Wi-Fi 6 Router"),
            (categories[2], "Managed Gigabit Switch"),
            (categories[3], "Mechanical Keyboard"),
            (categories[4], "Company Smartphone"),
            (categories[5], "Rackmount NAS Storage"),
            (categories[6], "4K Conference Webcam"),
            (categories[8], "Online Double-Conversion UPS"),
        ]
        asset_types = []
        for cat, type_name in asset_types_data:
            atype, _ = AssetType.objects.get_or_create(
                category=cat,
                asset_type_name=type_name,
                defaults={"is_active": True},
            )
            asset_types.append(atype)

        # 3. ServiceLocation (10 records)
        locations_data = [
            (
                "Head Office IT Store",
                "Banani, Road 11, Dhaka",
                "+8801711000001",
                "itstore@company.com",
            ),
            (
                "Mirpur Branch Office",
                "Mirpur-10, Rokeya Sarani, Dhaka",
                "+8801711000002",
                "mirpur@company.com",
            ),
            (
                "Uttara Satellite Hub",
                "Sector 7, Uttara, Dhaka",
                "+8801711000003",
                "uttara@company.com",
            ),
            (
                "Gulshan Executive Suite",
                "Gulshan-2 Avenue, Dhaka",
                "+8801711000004",
                "gulshan@company.com",
            ),
            (
                "Dhanmondi Operations Center",
                "Satmasjid Road, Dhanmondi, Dhaka",
                "+8801711000005",
                "dhanmondi@company.com",
            ),
            (
                "Apple Authorized Service Center",
                "Gulshan-1, Dhaka",
                "+8801711000006",
                "support@applecare-bd.com",
            ),
            (
                "Dell & Lenovo Enterprise Care",
                "Multiplan Center, Elephant Road, Dhaka",
                "+8801711000007",
                "service@enterprise-care.com",
            ),
            (
                "Central Warehouse & Staging",
                "Tejgaon Industrial Area, Dhaka",
                "+8801711000008",
                "warehouse@company.com",
            ),
            (
                "Network Operations Lab",
                "Banani, Block C, Dhaka",
                "+8801711000009",
                "noc@company.com",
            ),
            (
                "Cisco & MikroTik Repair Vendor",
                "Kawran Bazar, Dhaka",
                "+8801711000010",
                "rma@netvendor.com",
            ),
        ]
        locations = []
        for name, addr, phone, email in locations_data:
            loc, _ = ServiceLocation.objects.get_or_create(
                service_location_name=name,
                defaults={
                    "address": addr,
                    "phone_number": phone,
                    "email": email,
                    "is_active": True,
                },
            )
            locations.append(loc)

        # 4. Departments (10 records)
        department_names = [
            "Software Engineering",
            "DevOps & Infrastructure",
            "Quality Assurance",
            "Product Management",
            "UI/UX Design",
            "Human Resources",
            "Finance & Accounting",
            "Sales & Business Development",
            "Customer Success",
            "IT Operations & Security",
        ]
        departments = []
        for d_name in department_names:
            dept, _ = Department.objects.get_or_create(department_name=d_name)
            departments.append(dept)

        # 5. Employees (12 records — including your requested names)
        employees_data = [
            (
                "Sakib Loskor",
                "sakib.loskor@company.com",
                departments[0],
                "Full Stack Software Engineer",
            ),
            ("Rapu", "rapu@company.com", departments[0], "Backend Developer"),
            ("Rakib", "rakib@company.com", departments[1], "DevOps Engineer"),
            ("Turjo", "turjo@company.com", departments[2], "QA Automation Lead"),
            (
                "Tanvir",
                "tanvir@company.com",
                departments[9],
                "IT Systems Administrator",
            ),
            (
                "Nusrat Jahan",
                "nusrat.jahan@company.com",
                departments[3],
                "Product Manager",
            ),
            (
                "Farhan Ahmed",
                "farhan.ahmed@company.com",
                departments[4],
                "Senior UI/UX Designer",
            ),
            (
                "Mehedi Hasan",
                "mehedi.hasan@company.com",
                departments[0],
                "Frontend React Developer",
            ),
            (
                "Sadia Afrin",
                "sadia.afrin@company.com",
                departments[5],
                "HR Business Partner",
            ),
            (
                "Tariqul Islam",
                "tariqul.islam@company.com",
                departments[6],
                "Senior Financial Analyst",
            ),
            (
                "Rafiul Karim",
                "rafiul.karim@company.com",
                departments[7],
                "Enterprise Account Executive",
            ),
            (
                "Maliha Chowdhury",
                "maliha.chowdhury@company.com",
                departments[8],
                "Technical Support Specialist",
            ),
        ]
        employees = []
        for full_name, email, dept, title in employees_data:
            emp, _ = Employee.objects.get_or_create(
                email=email,
                defaults={
                    "full_name": full_name,
                    "department": dept,
                    "job_title": title,
                    "is_active": True,
                },
            )
            employees.append(emp)

        # 6. Assets (16 records across all statuses)
        today = date.today()
        assets_data = [
            (
                "AST-1001",
                "SN-MBP-90101",
                'MacBook Pro 14" M3 Pro',
                asset_types[0],
                locations[0],
                245000,
                Asset.StatusChoices.ASSIGNED,
            ),
            (
                "AST-1002",
                "SN-MBP-90102",
                'MacBook Pro 14" M3 Pro',
                asset_types[0],
                locations[0],
                245000,
                Asset.StatusChoices.ASSIGNED,
            ),
            (
                "AST-1003",
                "SN-DEL-90103",
                "Dell XPS 15 9530",
                asset_types[0],
                locations[1],
                195000,
                Asset.StatusChoices.ASSIGNED,
            ),
            (
                "AST-1004",
                "SN-LEN-90104",
                "Lenovo ThinkPad X1 Carbon",
                asset_types[1],
                locations[0],
                168000,
                Asset.StatusChoices.ASSIGNED,
            ),
            (
                "AST-1005",
                "SN-LEN-90105",
                "Lenovo ThinkPad T14 Gen 4",
                asset_types[1],
                locations[2],
                135000,
                Asset.StatusChoices.ASSIGNED,
            ),
            (
                "AST-1006",
                "SN-MON-90106",
                'Dell UltraSharp 27" 4K U2723QE',
                asset_types[3],
                locations[0],
                68000,
                Asset.StatusChoices.ASSIGNED,
            ),
            (
                "AST-1007",
                "SN-MON-90107",
                'LG 27" 4K IPS Monitor',
                asset_types[3],
                locations[1],
                54000,
                Asset.StatusChoices.AVAILABLE,
            ),
            (
                "AST-1008",
                "SN-MBP-90108",
                'MacBook Air 13" M2',
                asset_types[1],
                locations[0],
                142000,
                Asset.StatusChoices.AVAILABLE,
            ),
            (
                "AST-1009",
                "SN-WKS-90109",
                "HP Z2 Tower G9 Workstation",
                asset_types[2],
                locations[8],
                210000,
                Asset.StatusChoices.AVAILABLE,
            ),
            (
                "AST-1010",
                "SN-NET-90110",
                "Ubiquiti UniFi Dream Machine Pro",
                asset_types[5],
                locations[8],
                58000,
                Asset.StatusChoices.AVAILABLE,
            ),
            (
                "AST-1011",
                "SN-SWC-90111",
                "Cisco Catalyst 24-Port Switch",
                asset_types[6],
                locations[8],
                85000,
                Asset.StatusChoices.AVAILABLE,
            ),
            (
                "AST-1012",
                "SN-KEY-90112",
                "Keychron Q1 Pro Mechanical Keyboard",
                asset_types[7],
                locations[0],
                19500,
                Asset.StatusChoices.AVAILABLE,
            ),
            (
                "AST-1013",
                "SN-PHN-90113",
                "iPhone 15 Pro Test Device",
                asset_types[8],
                locations[0],
                155000,
                Asset.StatusChoices.IN_REPAIR,
            ),
            (
                "AST-1014",
                "SN-DEL-90114",
                "Dell Latitude 5540",
                asset_types[1],
                locations[6],
                122000,
                Asset.StatusChoices.IN_REPAIR,
            ),
            (
                "AST-1015",
                "SN-UPS-90115",
                "APC Smart-UPS 3000VA",
                asset_types[11],
                locations[7],
                92000,
                Asset.StatusChoices.DAMAGED,
            ),
            (
                "AST-1016",
                "SN-MON-90116",
                'Samsung 24" Curved Monitor',
                asset_types[4],
                locations[7],
                22000,
                Asset.StatusChoices.RETIRED,
            ),
        ]
        assets = []
        for idx, (tag, serial, name, a_type, loc, cost, status) in enumerate(
            assets_data
        ):
            purchase_dt = today - timedelta(days=120 + idx * 25)
            warranty_dt = purchase_dt + timedelta(days=730)
            asset, _ = Asset.objects.get_or_create(
                asset_tag=tag,
                defaults={
                    "serial_no": serial,
                    "asset_name": name,
                    "asset_type": a_type,
                    "service_location": loc,
                    "purchase_date": purchase_dt,
                    "purchase_cost": cost,
                    "warranty_expire": warranty_dt,
                    "status": status,
                    "note": f"Standard company-issued {a_type.asset_type_name}.",
                },
            )
            assets.append(asset)

        # 7. AssetAssignments (12 records: 6 active matching ASSIGNED assets + 6 returned history)
        if not AssetAssignment.objects.exists():
            # 6 Active assignments (for AST-1001 through AST-1006)
            active_pairs = [
                (
                    assets[0],
                    employees[0],
                    "Brand new in box with 96W MagSafe charger",
                ),  # Sakib Loskor
                (
                    assets[1],
                    employees[1],
                    "Good condition, charger & USB-C hub included",
                ),  # Rapu
                (
                    assets[2],
                    employees[2],
                    "Clean chassis, 130W adapter included",
                ),  # Rakib
                (
                    assets[3],
                    employees[3],
                    "Good condition, sleeve & charger included",
                ),  # Turjo
                (
                    assets[4],
                    employees[4],
                    "Mint condition, issued for IT admin duties",
                ),  # Tanvir
                (
                    assets[5],
                    employees[5],
                    "Includes DisplayPort & USB-C upstream cables",
                ),  # Nusrat Jahan
            ]
            for asset, emp, cond in active_pairs:
                AssetAssignment.objects.create(
                    asset=asset,
                    employee=emp,
                    expected_return_date=today + timedelta(days=180),
                    condition_on_assign=cond,
                )

            # 6 Completed/Returned assignments (historical records)
            past_pairs = [
                (
                    assets[6],
                    employees[6],
                    "Good - original stand included",
                    "Good - no dead pixels",
                ),
                (
                    assets[7],
                    employees[7],
                    "Good - charger included",
                    "Good - minor wear on bottom",
                ),
                (
                    assets[8],
                    employees[8],
                    "Tested and benchmarked",
                    "Good - wiped and reset",
                ),
                (
                    assets[9],
                    employees[9],
                    "Configured with office VLANs",
                    "Good - factory reset",
                ),
                (assets[10], employees[10], "Rack ears & power cord included", "Good"),
                (
                    assets[11],
                    employees[11],
                    "New with USB receiver & cable",
                    "Good - cleaned",
                ),
            ]
            for i, (asset, emp, cond_out, cond_in) in enumerate(past_pairs):
                rec = AssetAssignment.objects.create(
                    asset=asset,
                    employee=emp,
                    expected_return_date=today - timedelta(days=15 + i * 5),
                    returned_date=timezone.now() - timedelta(days=10 + i * 5),
                    condition_on_assign=cond_out,
                    condition_on_return=cond_in,
                )

        # 8. MaintenanceLogs (10 records: 2 active matching IN_REPAIR assets + 8 completed)
        if not MaintenanceLog.objects.exists():
            maintenance_data = [
                # 2 Active tickets matching AST-1013 and AST-1014 (In_Repair)
                (
                    assets[12],
                    locations[5],
                    "Cracked rear glass & battery health degraded below 78%",
                    today - timedelta(days=3),
                    None,
                    Decimal("18500.00"),
                    MaintenanceLog.MaintenanceStatus.IN_PROGRESS,
                ),
                (
                    assets[13],
                    locations[6],
                    "USB-C charging port intermittent power delivery",
                    today - timedelta(days=1),
                    None,
                    Decimal("6500.00"),
                    MaintenanceLog.MaintenanceStatus.SCHEDULED,
                ),
                # 8 Completed historical tickets
                (
                    assets[0],
                    locations[5],
                    "Keyboard keycap replacement under service plan",
                    today - timedelta(days=90),
                    today - timedelta(days=87),
                    Decimal("3500.00"),
                    MaintenanceLog.MaintenanceStatus.COMPLETED,
                ),
                (
                    assets[2],
                    locations[6],
                    "Thermal paste repasting & cooling fan cleaning",
                    today - timedelta(days=75),
                    today - timedelta(days=73),
                    Decimal("2500.00"),
                    MaintenanceLog.MaintenanceStatus.COMPLETED,
                ),
                (
                    assets[3],
                    locations[6],
                    "BIOS firmware recovery and SSD health check",
                    today - timedelta(days=60),
                    today - timedelta(days=59),
                    Decimal("1500.00"),
                    MaintenanceLog.MaintenanceStatus.COMPLETED,
                ),
                (
                    assets[4],
                    locations[6],
                    "Trackpad click mechanism recalibration",
                    today - timedelta(days=50),
                    today - timedelta(days=48),
                    Decimal("2200.00"),
                    MaintenanceLog.MaintenanceStatus.COMPLETED,
                ),
                (
                    assets[7],
                    locations[5],
                    "Display hinge tension adjustment",
                    today - timedelta(days=42),
                    today - timedelta(days=40),
                    Decimal("4000.00"),
                    MaintenanceLog.MaintenanceStatus.COMPLETED,
                ),
                (
                    assets[8],
                    locations[6],
                    "Upgraded workstation RAM from 32GB to 64GB ECC",
                    today - timedelta(days=35),
                    today - timedelta(days=34),
                    Decimal("14000.00"),
                    MaintenanceLog.MaintenanceStatus.COMPLETED,
                ),
                (
                    assets[10],
                    locations[9],
                    "Replaced faulty SFP+ uplink transceiver module",
                    today - timedelta(days=25),
                    today - timedelta(days=23),
                    Decimal("7800.00"),
                    MaintenanceLog.MaintenanceStatus.COMPLETED,
                ),
                (
                    assets[14],
                    locations[7],
                    "Battery bank load test & inverter inspection",
                    today - timedelta(days=14),
                    today - timedelta(days=12),
                    Decimal("5500.00"),
                    MaintenanceLog.MaintenanceStatus.COMPLETED,
                ),
            ]
            for asset, loc, desc, m_date, c_date, cost, status in maintenance_data:
                MaintenanceLog.objects.create(
                    asset=asset,
                    service_location=loc,
                    issue_description=desc,
                    maintenance_date=m_date,
                    completion_date=c_date,
                    cost=cost,
                    status=status,
                )

        self.stdout.write(
            self.style.SUCCESS(
                "Successfully seeded all 8 tables with 10+ records each!"
            )
        )
