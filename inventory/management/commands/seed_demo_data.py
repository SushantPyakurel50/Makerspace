"""
Seeds the database with sample makerspace data featuring Nepal's
secondary-sector (manufacturing, cottage industry & craft SME) equipment
and products, priced in Nepali Rupees (Rs. / NPR).

Usage:
    python manage.py seed_demo_data
"""

from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from inventory.models import Booking, Category, Equipment, MaintenanceRecord, Member


class Command(BaseCommand):
    help = "Populate the database with Nepali secondary-sector makerspace data (priced in Rs.)."

    def handle(self, *args, **options):
        now = timezone.now()

        # ---------------- Categories (Zones) ----------------
        printing, _ = Category.objects.get_or_create(
            category_name="3D Printing",
            defaults={"description": "FDM and resin printers, filament & prototyping tools"},
        )
        woodworking, _ = Category.objects.get_or_create(
            category_name="Woodworking",
            defaults={"description": "Saws, sanders, and traditional Newari woodcarving tools"},
        )
        electronics, _ = Category.objects.get_or_create(
            category_name="Electronics",
            defaults={"description": "Soldering stations, oscilloscopes, and PCB prototyping"},
        )
        textiles, _ = Category.objects.get_or_create(
            category_name="Nepali Textiles & Handloom",
            defaults={"description": "Dhaka weaving, Chyangra Pashmina spinning, felt & hemp bag SMEs"},
        )
        metalwork, _ = Category.objects.get_or_create(
            category_name="Metalwork & Singing Bowls",
            defaults={"description": "Patan lost-wax bronze casting, brass engraving & singing bowl craft"},
        )
        lokta_paper, _ = Category.objects.get_or_create(
            category_name="Lokta Paper & Eco Packaging",
            defaults={"description": "Baglung/Dolakha handmade Lokta paper, bookbinding & Dona leaf/paper presses"},
        )
        pottery, _ = Category.objects.get_or_create(
            category_name="Ceramics & Bhaktapur Pottery",
            defaults={"description": "Terracotta wheels and studio kilns inspired by Bhaktapur Prajapati craft"},
        )
        laser_cnc, _ = Category.objects.get_or_create(
            category_name="Laser & CNC Fabrication",
            defaults={"description": "Desktop laser engravers and CNC routers for Nepali SME signage & bamboo craft"},
        )
        agro_pack, _ = Category.objects.get_or_create(
            category_name="Agro-Processing & Packaging",
            defaults={"description": "Small-scale spice grinding and heat-seal pouch machines for local food SMEs"},
        )

        # ---------------- Members ----------------
        asha, _ = Member.objects.get_or_create(
            email="asha.rai@example.com",
            defaults={
                "first_name": "Asha", "last_name": "Rai",
                "phone": "9800000001", "membership_type": Member.MembershipType.STUDENT,
            },
        )
        bikash, _ = Member.objects.get_or_create(
            email="bikash.thapa@example.com",
            defaults={
                "first_name": "Bikash", "last_name": "Thapa",
                "phone": "9800000002", "membership_type": Member.MembershipType.STAFF,
            },
        )
        sunita, _ = Member.objects.get_or_create(
            email="sunita.gurung@example.com",
            defaults={
                "first_name": "Sunita", "last_name": "Gurung",
                "phone": "9800000003", "membership_type": Member.MembershipType.COMMUNITY,
            },
        )

        # ---------------- Equipment / Products (NPR / Rs.) ----------------
        catalog = [
            # Core makerspace equipment (updated to realistic Nepal NPR prices)
            ("SN-3DP-001", "Prusa MK4 3D Printer", printing, "2024-02-10", Decimal("125000.00")),
            ("SN-3DP-002", "Resin Printer Elegoo", printing, "2024-05-01", Decimal("42500.00")),
            ("SN-WW-001", "Table Saw DeWalt", woodworking, "2023-08-15", Decimal("86500.00")),
            ("SN-WW-002", "Newari Woodcarving Chisel Set", woodworking, "2024-09-12", Decimal("14500.00")),
            ("SN-EL-001", "Soldering Station Hakko", electronics, "2024-01-20", Decimal("19800.00")),
            ("SN-EL-002", "Digital Oscilloscope Bench Unit", electronics, "2024-10-04", Decimal("54000.00")),

            # Nepali Secondary-Sector Cottage Industry & Manufacturing SME Products
            ("SN-TXT-001", "Handloom Dhaka Weaving Loom", textiles, "2024-06-18", Decimal("45000.00")),
            ("SN-TXT-002", "Pure Chyangra Pashmina Spinning Wheel", textiles, "2024-07-02", Decimal("32000.00")),
            ("SN-TXT-003", "Industrial Felt Needle-Punch Kit", textiles, "2024-08-11", Decimal("28500.00")),
            ("SN-TXT-004", "Hemp & Allo Heavy-Duty Sewing Machine", textiles, "2024-11-05", Decimal("58000.00")),

            ("SN-MET-001", "Lost-Wax Casting Furnace (Patan Spec)", metalwork, "2024-03-22", Decimal("95000.00")),
            ("SN-MET-002", "Hand-Hammered Singing Bowl Anvil Set", metalwork, "2024-04-14", Decimal("18500.00")),
            ("SN-MET-003", "Brass Engraving & Etching Station", metalwork, "2024-10-21", Decimal("24000.00")),

            ("SN-LP-001", "Lokta Pulp Deckle & Screening Vat", lokta_paper, "2024-05-19", Decimal("16500.00")),
            ("SN-LP-002", "Hydraulic Paper Plate (Dona) Press", lokta_paper, "2024-08-29", Decimal("85000.00")),
            ("SN-LP-003", "Lokta Journal Bookbinding Press", lokta_paper, "2024-09-28", Decimal("22000.00")),

            ("SN-POT-001", "Bhaktapur Electric Pottery Wheel", pottery, "2024-04-09", Decimal("48000.00")),
            ("SN-POT-002", "Tabletop Ceramic Firing Kiln", pottery, "2024-10-15", Decimal("135000.00")),

            ("SN-FAB-001", "xTool M2 Desktop Laser Engraver", laser_cnc, "2025-01-12", Decimal("245000.00")),
            ("SN-FAB-002", "Compact CNC Bamboo & Wood Router", laser_cnc, "2025-02-04", Decimal("115000.00")),

            ("SN-AGR-001", "Mini Spice Pulverizer & Grinder", agro_pack, "2024-11-18", Decimal("62000.00")),
            ("SN-AGR-002", "Heat-Seal Pouch Packaging Machine", agro_pack, "2024-12-03", Decimal("34500.00")),
        ]

        created_map = {}
        for serial, name, cat, pdate, cost in catalog:
            item, created = Equipment.objects.get_or_create(
                serial_number=serial,
                defaults={
                    "name": name,
                    "category": cat,
                    "purchase_date": pdate,
                    "replacement_cost": cost,
                },
            )
            # Keep existing seeded items updated to NPR pricing if still on old low USD values
            if not created and item.replacement_cost < Decimal("2000.00"):
                item.replacement_cost = cost
                item.save(update_fields=["replacement_cost"])
            created_map[serial] = item

        printer = created_map["SN-3DP-001"]
        resin_printer = created_map["SN-3DP-002"]
        table_saw = created_map["SN-WW-001"]

        # ---------------- Sample Bookings & Maintenance ----------------
        overdue, created = Booking.objects.get_or_create(
            member=asha, equipment=printer,
            defaults={"due_date": now - timedelta(days=2), "status": Booking.Status.OVERDUE},
        )
        if created:
            printer.status = Equipment.Status.BOOKED
            printer.save(update_fields=["status"])

        active, created = Booking.objects.get_or_create(
            member=bikash, equipment=table_saw,
            defaults={"due_date": now + timedelta(days=2), "status": Booking.Status.ACTIVE},
        )
        if created:
            table_saw.status = Equipment.Status.BOOKED
            table_saw.save(update_fields=["status"])

        MaintenanceRecord.objects.get_or_create(
            equipment=resin_printer,
            description="Resin vat needs replacement, cracked on one edge",
        )

        self.stdout.write(
            self.style.SUCCESS(
                f"Sample Nepali secondary-sector data loaded ({len(catalog)} products in Rs./NPR)."
            )
        )
