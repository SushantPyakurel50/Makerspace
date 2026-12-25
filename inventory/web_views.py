"""
Web GUI presentation layer.

Thin, server-rendered views that call the same business service layer
(services.py) and query layer (queries.py) used by the REST API - so the
GUI and the JSON API never drift out of sync with each other.
"""

from decimal import Decimal

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from chatbot.engine import get_engine_info
from . import queries
from .forms import (
    BookingForm,
    CategoryForm,
    EquipmentForm,
    MaintenanceRecordForm,
    MemberForm,
)
from .models import Booking, Category, Equipment, MaintenanceRecord, Member
from .services import (
    BookingError,
    BookingService,
    CategoryService,
    EquipmentService,
    LATE_FEE_PER_DAY,
    MaintenanceService,
    MemberService,
)


def _equipment_image_path(item: Equipment) -> str:
    """Assign a cohesive cinematic studio image based on item name or category."""
    name_l = item.name.lower()
    cat_l = item.category.category_name.lower()
    if any(k in name_l or k in cat_l for k in ["dhaka", "pashmina", "felt", "hemp", "allo", "textile", "handloom", "loom", "sewing"]):
        return "images/hero-forge.jpg"
    if any(k in name_l or k in cat_l for k in ["singing bowl", "lost-wax", "casting", "brass", "bronze", "metal", "anvil", "patan"]):
        return "images/cat-metal.jpg"
    if any(k in name_l or k in cat_l for k in ["pottery", "ceramic", "kiln", "terracotta", "bhaktapur", "lokta", "paper", "dona", "bookbinding"]):
        return "images/cat-wood.jpg"
    if "resin" in name_l or "elegoo" in name_l or "sla" in name_l:
        return "images/cat-resin.jpg"
    if "3d" in cat_l or "print" in cat_l or "prusa" in name_l:
        return "images/cat-3dprint.jpg"
    if any(k in name_l or k in cat_l for k in ["wood", "saw", "dewalt", "sander", "carving", "chisel", "cnc", "bamboo"]):
        return "images/cat-wood.jpg"
    if any(k in name_l or k in cat_l for k in ["electronic", "solder", "hakko", "pcb", "oscilloscope", "laser", "agro", "spice", "pouch"]):
        return "images/cat-electronics.jpg"
    return "images/hero-forge.jpg"


def _enrich_equipment(equipment_items):
    """Attach open maintenance flags, active booking info, and artwork paths."""
    open_maint_map = {}
    for rec in MaintenanceRecord.objects.filter(resolved_date__isnull=True).order_by("-reported_date"):
        open_maint_map.setdefault(rec.equipment_id, rec.description)

    active_booking_map = {}
    for b in (
        Booking.objects.select_related("member")
        .filter(status__in=[Booking.Status.ACTIVE, Booking.Status.OVERDUE])
        .order_by("due_date")
    ):
        active_booking_map.setdefault(b.equipment_id, b)

    util_map = {
        r["equipment_id"]: r for r in queries.query_equipment_utilization_report()
    }

    for item in equipment_items:
        item.open_maintenance_note = open_maint_map.get(item.equipment_id, "")
        item.has_open_maintenance = bool(item.open_maintenance_note)
        item.active_booking = active_booking_map.get(item.equipment_id)
        item.image_path = _equipment_image_path(item)
        util = util_map.get(item.equipment_id, {})
        item.total_bookings = util.get("total_bookings", 0)
        item.late_returns = util.get("late_returns", 0)
    return equipment_items


@ensure_csrf_cookie
def dashboard(request):
    equipment_items = _enrich_equipment(list(EquipmentService.list_equipment()))
    available_items = [e for e in equipment_items if e.status == Equipment.Status.AVAILABLE]
    booked_items = [e for e in equipment_items if e.status == Equipment.Status.BOOKED]
    maintenance_items = [e for e in equipment_items if e.status == Equipment.Status.MAINTENANCE]

    # Pick a compelling hero item (prefer available without open maintenance, else first)
    clean_avail = [e for e in available_items if not e.has_open_maintenance]
    hero_item = clean_avail[0] if clean_avail else (equipment_items[0] if equipment_items else None)

    overdue_rows = queries.query_overdue_bookings_report()
    for row in overdue_rows:
        row["estimated_fee"] = (LATE_FEE_PER_DAY * Decimal(max(0, row["days_overdue"]))).quantize(
            Decimal("0.01")
        )

    active_bookings_list = list(
        Booking.objects.select_related("member", "equipment", "equipment__category")
        .filter(status__in=[Booking.Status.ACTIVE, Booking.Status.OVERDUE])
        .order_by("due_date")
    )
    for b in active_bookings_list:
        b.image_path = _equipment_image_path(b.equipment)

    # Top booked ranking row (NetMirror/Netflix "Top 10" style)
    top_ranked = sorted(
        equipment_items,
        key=lambda e: (-e.total_bookings, 0 if e.status == Equipment.Status.AVAILABLE else 1, e.name),
    )[:10]

    # Category-based horizontal carousel rows
    categories = list(CategoryService.list_categories())
    category_rows = []
    for cat in categories:
        cat_items = [e for e in equipment_items if e.category_id == cat.category_id]
        if cat_items:
            category_rows.append({"category": cat, "items": cat_items})

    open_maintenance = list(
        MaintenanceRecord.objects.select_related("equipment")
        .filter(resolved_date__isnull=True)
        .order_by("-reported_date")
    )

    context = {
        "member_count": Member.objects.count(),
        "category_count": len(categories),
        "categories": categories,
        "equipment_count": len(equipment_items),
        "available_count": len(available_items),
        "booked_count": len(booked_items),
        "maintenance_count": len(maintenance_items),
        "active_bookings_count": len(active_bookings_list),
        "active_bookings_list": active_bookings_list,
        "overdue_count": len(overdue_rows),
        "overdue_rows": overdue_rows[:6],
        "hero_item": hero_item,
        "available_items": available_items,
        "top_ranked": top_ranked,
        "all_equipment": equipment_items,
        "category_rows": category_rows,
        "open_maintenance": open_maintenance,
        "open_maintenance_count": len(open_maintenance),
        "alert_count": len(overdue_rows) + len(open_maintenance),
        "ai_engine": get_engine_info(),
        "late_fee_per_day": LATE_FEE_PER_DAY,
    }
    return render(request, "inventory/dashboard.html", context)


# ------------------------------ Category ---------------------------------

def category_list(request):
    categories = list(CategoryService.list_categories())
    equipment_all = list(Equipment.objects.all())
    for cat in categories:
        cat_items = [e for e in equipment_all if e.category_id == cat.category_id]
        cat.total_items = len(cat_items)
        cat.available_items = sum(1 for e in cat_items if e.status == Equipment.Status.AVAILABLE)
        cat_l = cat.category_name.lower()
        if any(k in cat_l for k in ["textile", "handloom", "dhaka", "pashmina"]):
            cat.image_path = "images/hero-forge.jpg"
        elif any(k in cat_l for k in ["metal", "singing bowl"]):
            cat.image_path = "images/cat-metal.jpg"
        elif any(k in cat_l for k in ["pottery", "ceramic", "lokta", "paper"]):
            cat.image_path = "images/cat-wood.jpg"
        elif "3d" in cat_l or "print" in cat_l:
            cat.image_path = "images/cat-3dprint.jpg"
        elif any(k in cat_l for k in ["wood", "cnc"]):
            cat.image_path = "images/cat-wood.jpg"
        elif any(k in cat_l for k in ["electronic", "laser", "agro"]):
            cat.image_path = "images/cat-electronics.jpg"
        else:
            cat.image_path = "images/hero-forge.jpg"
    return render(request, "inventory/category_list.html", {
        "categories": categories,
    })


def category_form(request, category_id=None):
    instance = get_object_or_404(Category, pk=category_id) if category_id else None
    if request.method == "POST":
        form = CategoryForm(request.POST, instance=instance)
        if form.is_valid():
            form.save()
            messages.success(request, "Category saved.")
            return redirect("category_list")
    else:
        form = CategoryForm(instance=instance)
    return render(request, "inventory/generic_form.html", {
        "form": form, "title": "Category", "back_url": "category_list",
    })


@require_POST
def category_delete(request, category_id):
    CategoryService.delete_category(category_id)
    messages.success(request, "Category deleted.")
    return redirect("category_list")


# ------------------------------- Member -----------------------------------

def member_list(request):
    return render(request, "inventory/member_list.html", {
        "members": MemberService.list_members(),
    })


def member_form(request, member_id=None):
    instance = get_object_or_404(Member, pk=member_id) if member_id else None
    if request.method == "POST":
        form = MemberForm(request.POST, instance=instance)
        if form.is_valid():
            form.save()
            messages.success(request, "Member saved.")
            return redirect("member_list")
    else:
        form = MemberForm(instance=instance)
    return render(request, "inventory/generic_form.html", {
        "form": form, "title": "Member", "back_url": "member_list",
    })


@require_POST
def member_delete(request, member_id):
    MemberService.delete_member(member_id)
    messages.success(request, "Member deleted.")
    return redirect("member_list")


def member_bookings(request, member_id):
    member = get_object_or_404(Member, pk=member_id)
    rows = queries.query_member_bookings(member_id)
    return render(request, "inventory/member_bookings.html", {
        "member": member, "rows": rows,
    })


# ------------------------------ Equipment ----------------------------------

def equipment_list(request):
    items = _enrich_equipment(list(EquipmentService.list_equipment()))
    categories = list(CategoryService.list_categories())
    selected_category = request.GET.get("category", "").strip()
    selected_status = request.GET.get("status", "").strip().upper()
    search_query = request.GET.get("q", "").strip()

    filtered = items
    if selected_category:
        filtered = [e for e in filtered if str(e.category_id) == selected_category]
    if selected_status:
        filtered = [e for e in filtered if e.status == selected_status]
    if search_query:
        ql = search_query.lower()
        filtered = [
            e for e in filtered
            if ql in e.name.lower()
            or ql in e.serial_number.lower()
            or ql in e.category.category_name.lower()
        ]

    return render(request, "inventory/equipment_list.html", {
        "equipment_items": filtered,
        "total_count": len(items),
        "available_count": sum(1 for e in items if e.status == Equipment.Status.AVAILABLE),
        "categories": categories,
        "selected_category": selected_category,
        "selected_status": selected_status,
        "search_query": search_query,
        "status_choices": Equipment.Status.choices,
    })


def equipment_form(request, equipment_id=None):
    instance = get_object_or_404(Equipment, pk=equipment_id) if equipment_id else None
    if request.method == "POST":
        form = EquipmentForm(request.POST, instance=instance)
        if form.is_valid():
            form.save()
            messages.success(request, "Equipment saved.")
            return redirect("equipment_list")
    else:
        form = EquipmentForm(instance=instance)
    return render(request, "inventory/generic_form.html", {
        "form": form, "title": "Equipment", "back_url": "equipment_list",
    })


@require_POST
def equipment_delete(request, equipment_id):
    EquipmentService.delete_equipment(equipment_id)
    messages.success(request, "Equipment deleted.")
    return redirect("equipment_list")


def equipment_maintenance(request, equipment_id):
    equipment = get_object_or_404(Equipment, pk=equipment_id)
    records = queries.query_maintenance_history(equipment_id)
    return render(request, "inventory/equipment_maintenance.html", {
        "equipment": equipment, "records": records,
    })


# ------------------------------- Booking -----------------------------------

def booking_list(request):
    bookings = list(BookingService.list_bookings())
    return render(request, "inventory/booking_list.html", {
        "bookings": bookings,
        "active_count": sum(1 for b in bookings if b.status == Booking.Status.ACTIVE),
        "overdue_count": sum(1 for b in bookings if b.status == Booking.Status.OVERDUE),
        "returned_count": sum(1 for b in bookings if b.status == Booking.Status.RETURNED),
    })


def booking_form(request):
    initial = {}
    equipment_param = request.GET.get("equipment")
    if equipment_param and equipment_param.isdigit():
        initial["equipment"] = int(equipment_param)

    if request.method == "POST":
        form = BookingForm(request.POST)
        if form.is_valid():
            try:
                BookingService.create_booking(
                    member_id=form.cleaned_data["member"].member_id,
                    equipment_id=form.cleaned_data["equipment"].equipment_id,
                    due_date=form.cleaned_data["due_date"],
                )
                messages.success(request, "Booking created.")
                return redirect("booking_list")
            except BookingError as exc:
                messages.error(request, str(exc))
    else:
        form = BookingForm(initial=initial)
    return render(request, "inventory/generic_form.html", {
        "form": form,
        "title": "New Booking",
        "back_url": "booking_list",
        "hint": f"Tip: Late returns accrue Rs. {LATE_FEE_PER_DAY}/day. Returns are finalized asynchronously in the background.",
    })


@require_POST
def booking_return(request, booking_id):
    try:
        BookingService.return_equipment(booking_id)
        messages.success(
            request,
            "Return recorded. Late fee & equipment status are finalizing in the background.",
        )
    except BookingError as exc:
        messages.error(request, str(exc))
    return redirect("booking_list")


@require_POST
def booking_cancel(request, booking_id):
    try:
        BookingService.cancel_booking(booking_id)
        messages.success(request, "Booking cancelled.")
    except BookingError as exc:
        messages.error(request, str(exc))
    return redirect("booking_list")


@require_POST
def booking_delete(request, booking_id):
    BookingService.delete_booking(booking_id)
    messages.success(request, "Booking deleted.")
    return redirect("booking_list")


# --------------------------- Maintenance Record -------------------------------

def maintenance_list(request):
    records = list(MaintenanceService.list_records())
    return render(request, "inventory/maintenance_list.html", {
        "records": records,
        "open_count": sum(1 for r in records if r.resolved_date is None),
        "resolved_count": sum(1 for r in records if r.resolved_date is not None),
    })


def maintenance_form(request):
    initial = {}
    equipment_param = request.GET.get("equipment")
    if equipment_param and equipment_param.isdigit():
        initial["equipment"] = int(equipment_param)

    if request.method == "POST":
        form = MaintenanceRecordForm(request.POST)
        if form.is_valid():
            MaintenanceService.create_record(**form.cleaned_data)
            messages.success(request, "Maintenance record logged; equipment marked under maintenance.")
            return redirect("maintenance_list")
    else:
        form = MaintenanceRecordForm(initial=initial)
    return render(request, "inventory/generic_form.html", {
        "form": form,
        "title": "Log Maintenance Issue",
        "back_url": "maintenance_list",
        "hint": "Logging an issue automatically sets the equipment status to Under Maintenance.",
    })


@require_POST
def maintenance_resolve(request, record_id):
    MaintenanceService.resolve_record(record_id)
    messages.success(request, "Marked resolved; equipment is available again.")
    return redirect("maintenance_list")


# --------------------------------- Reports -----------------------------------

@ensure_csrf_cookie
def report_overdue(request):
    rows = queries.query_overdue_bookings_report()
    total_est_fees = Decimal("0.00")
    for row in rows:
        fee = (LATE_FEE_PER_DAY * Decimal(max(0, row["days_overdue"]))).quantize(Decimal("0.01"))
        row["estimated_fee"] = fee
        total_est_fees += fee
    return render(request, "inventory/report_overdue.html", {
        "rows": rows,
        "total_est_fees": total_est_fees,
        "late_fee_per_day": LATE_FEE_PER_DAY,
    })


@ensure_csrf_cookie
def report_utilization(request):
    rows = queries.query_equipment_utilization_report()
    max_bookings = max((r["total_bookings"] for r in rows), default=1) or 1
    total_bookings = sum(r["total_bookings"] for r in rows)
    total_late_returns = sum(r["late_returns"] for r in rows)
    total_late_fees = sum((Decimal(str(r["total_late_fees"] or 0)) for r in rows), Decimal("0.00"))
    for row in rows:
        row["bar_pct"] = int(round((row["total_bookings"] / max_bookings) * 100)) if row["total_bookings"] else 0
    return render(request, "inventory/report_utilization.html", {
        "rows": rows,
        "total_bookings": total_bookings,
        "total_late_returns": total_late_returns,
        "total_late_fees": total_late_fees,
    })
