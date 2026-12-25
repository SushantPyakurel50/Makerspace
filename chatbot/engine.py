"""
Forge AI Engine — live database-grounded assistant for The Forge Makerspace.

Supports two seamless modes with zero extra pip dependencies:
1. Live LLM Mode (optional):
   Set GEMINI_API_KEY (or GOOGLE_API_KEY) for Google Gemini REST API, or
   OPENAI_API_KEY (with optional OPENAI_BASE_URL / OPENAI_MODEL) for any
   OpenAI-compatible endpoint. Every call is grounded with a real-time
   snapshot of the makerspace database.
2. Smart Local DB Mode (default, works 100% offline):
   Answers questions directly from the live Django ORM (equipment availability,
   bookings, overdue items, late fees, maintenance issues, utilization stats,
   members, categories, safety checklists, and project-to-tool recommendations).
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from decimal import Decimal
from typing import Any

from django.utils import timezone

from inventory import queries
from inventory.models import Booking, Category, Equipment, MaintenanceRecord, Member
from inventory.services import LATE_FEE_PER_DAY


SAFETY_GUIDES = {
    "3d printing": (
        "**3D Printing (FDM & Resin) Safety:**\n"
        "- Never touch the nozzle or heated bed during/just after printing (up to 260°C).\n"
        "- Keep the enclosure ventilated when printing ABS, ASA, or resin.\n"
        "- **Resin printers:** Always wear nitrile gloves, safety glasses, and a respirator; cure waste resin under UV before disposal.\n"
        "- Confirm the first layer adheres cleanly before leaving the printer running."
    ),
    "woodworking": (
        "**Woodworking, Newari Carving & Table Saw Safety:**\n"
        "- Always wear ANSI-rated safety glasses and hearing protection.\n"
        "- Remove rings, watches, dangling lanyards, and tie back long hair; no loose sleeves or gloves near spinning blades.\n"
        "- Use push sticks and featherboards on table saws — never reach past the blade guard.\n"
        "- Keep chisels sharp and always carve away from your hands and body.\n"
        "- Connect dust extraction before cutting and clear offcuts only after the blade fully stops."
    ),
    "metalwork": (
        "**Metalwork & Singing Bowl Casting Safety (Patan Spec):**\n"
        "- Wear heat-resistant leather gloves, safety visor, apron, and closed-toe boots near the lost-wax furnace.\n"
        "- Never bring water or damp molds anywhere near molten bronze or brass.\n"
        "- Ensure fume ventilation is running before melting metal or acid-etching brass.\n"
        "- Use hearing protection when hand-hammering singing bowls on the anvil."
    ),
    "textiles": (
        "**Textiles, Loom & Sewing Safety:**\n"
        "- Keep fingers and loose scarves clear of heavy-duty sewing needles and loom shuttles.\n"
        "- Always use needle guards and thimbles when working with felt needle-punch kits.\n"
        "- Wear a dust mask when processing dry raw Chyangra Pashmina, felt, or hemp fibers."
    ),
    "electronics": (
        "**Electronics & Soldering Safety:**\n"
        "- Turn on the fume extractor before heating the soldering iron.\n"
        "- Always return the iron to its weighted stand — never lay it on the bench.\n"
        "- Wear eye protection when clipping component leads to prevent flying wire ends.\n"
        "- Wash hands thoroughly after handling solder or flux; double-check polarity before powering boards."
    ),
    "general": (
        "**General Makerspace Safety Rules:**\n"
        "- Closed-toe shoes are mandatory across the entire workshop.\n"
        "- Safety glasses are required whenever cutting, drilling, sanding, or clipping leads.\n"
        "- Never bypass machine guards, interlocks, or emergency stops.\n"
        "- Log any cracked vat, dull blade, strange noise, or frayed cord in **Maintenance** immediately so the tool is taken offline.\n"
        "- Clean your bench and return all tools before leaving."
    ),
}

PROJECT_TOOL_RULES = [
    {
        "keywords": ["pcb", "circuit", "arduino", "esp32", "sensor", "led", "solder", "wire", "microcontroller", "electronics", "battery", "robot", "drone", "iot", "amp", "audio"],
        "category_hints": ["electronic", "solder", "circuit", "oscilloscope"],
        "equip_hints": ["solder", "hakko", "multimeter", "oscilloscope", "bench"],
        "label": "Electronics & Prototyping",
        "tip": "Tin your iron tip, use flux for clean joints, and verify continuity with a multimeter before powering up.",
        "safety_key": "electronics",
    },
    {
        "keywords": ["enclosure", "case", "bracket", "gear", "mount", "prototype", "figurine", "miniature", "stand", "holder", "shade", "lamp", "cosplay", "keychain", "model", "3d", "print", "pla", "petg", "resin", "robot", "drone", "housing", "knob"],
        "category_hints": ["3d", "print", "additive", "resin"],
        "equip_hints": ["prusa", "resin", "elegoo", "printer", "mk4", "ender", "bambu"],
        "label": "3D Printing & Custom Parts",
        "tip": "Use FDM (like Prusa MK4) for strong functional parts and Resin (like Elegoo) for fine surface detail and miniatures.",
        "safety_key": "3d printing",
    },
    {
        "keywords": ["wood", "shelf", "table", "chair", "box", "frame", "lamp", "base", "sign", "desk", "stand", "cabinet", "furniture", "cut", "plywood", "plank", "board", "saw", "carpentry", "carving", "newari", "chisel", "bamboo", "cnc", "laser"],
        "category_hints": ["wood", "carpentry", "lumber", "laser", "cnc"],
        "equip_hints": ["saw", "dewalt", "sander", "drill", "router", "chisel", "carving", "xtool", "cnc", "bamboo"],
        "label": "Woodworking, Newari Carving & CNC/Laser",
        "tip": "Measure twice, test cuts/engravings on scrap wood or bamboo, and sand progressively (80 -> 120 -> 220 grit) before applying finish.",
        "safety_key": "woodworking",
    },
    {
        "keywords": ["dhaka", "pashmina", "shawl", "topi", "felt", "hemp", "allo", "bag", "textile", "loom", "weave", "weaving", "sewing", "fabric", "garment", "handloom", "wool"],
        "category_hints": ["textile", "handloom", "dhaka", "pashmina"],
        "equip_hints": ["loom", "dhaka", "pashmina", "spinning", "felt", "hemp", "sewing"],
        "label": "Nepali Textiles & Handloom SMEs",
        "tip": "Pre-tension warp threads evenly for crisp Dhaka patterns; use heavy-duty needles when stitching wild Himalayan hemp/allo bags.",
        "safety_key": "textiles",
    },
    {
        "keywords": ["singing bowl", "bowl", "brass", "bronze", "copper", "metal", "cast", "casting", "lost-wax", "statue", "patan", "engrave", "etch", "bell", "anvil"],
        "category_hints": ["metal", "singing bowl"],
        "equip_hints": ["lost-wax", "furnace", "singing bowl", "anvil", "brass", "engraving"],
        "label": "Metalwork & Singing Bowls (Patan Craft)",
        "tip": "Preheat investment molds completely before pouring molten bronze; tune singing bowls gradually by checking harmonic pitch between hammer passes.",
        "safety_key": "metalwork",
    },
    {
        "keywords": ["lokta", "paper", "journal", "notebook", "packaging", "dona", "plate", "bookbinding", "pottery", "clay", "terracotta", "ceramic", "kiln", "bhaktapur", "vase", "planter", "wheel"],
        "category_hints": ["lokta", "paper", "pottery", "ceramic", "eco"],
        "equip_hints": ["lokta", "deckle", "dona", "bookbinding", "pottery", "wheel", "kiln"],
        "label": "Lokta Paper, Eco Packaging & Bhaktapur Pottery",
        "tip": "Dry Lokta sheets flat in direct sun on screening frames; always bisque-fire clay completely dry before glazing to prevent kiln cracks.",
        "safety_key": "general",
    },
    {
        "keywords": ["spice", "turmeric", "masala", "coffee", "tea", "agro", "food", "pouch", "seal", "grind", "grinder", "pulverizer"],
        "category_hints": ["agro", "packaging"],
        "equip_hints": ["spice", "pulverizer", "pouch", "heat-seal"],
        "label": "Agro-Processing & SME Packaging",
        "tip": "Ensure spices are fully dry before running the pulverizer, and verify heat-seal pouch temperature on a test sachet first.",
        "safety_key": "general",
    },
]

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "to", "for", "of", "in", "on",
    "at", "and", "or", "with", "my", "me", "i", "we", "you", "it", "this", "that",
    "can", "could", "would", "should", "do", "does", "did", "have", "has", "had",
    "how", "what", "when", "where", "who", "which", "any", "all", "show", "tell",
    "please", "need", "want", "looking", "help", "about", "there", "right", "now",
    "available", "book", "booking", "status", "check", "find", "list", "give", "get",
}


def get_engine_info() -> dict[str, Any]:
    """Return active AI provider metadata based on environment variables."""
    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if gemini_key:
        model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        return {
            "mode": "llm",
            "provider": "gemini",
            "model": model,
            "label": f"Gemini · {model}",
        }

    openai_key = os.environ.get("OPENAI_API_KEY")
    if openai_key:
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        return {
            "mode": "llm",
            "provider": "openai",
            "model": model,
            "label": f"OpenAI · {model}",
        }

    return {
        "mode": "local",
        "provider": "local",
        "model": "forge-db-v2",
        "label": "Forge Live-DB Engine",
    }


def build_workshop_context() -> dict[str, Any]:
    """Collect a real-time snapshot from the makerspace database."""
    now = timezone.now()
    categories = list(Category.objects.all().order_by("category_name"))
    equipment_items = list(
        Equipment.objects.select_related("category").order_by("category__category_name", "name")
    )
    members = list(Member.objects.all().order_by("first_name", "last_name"))
    active_bookings = list(
        Booking.objects.select_related("member", "equipment", "equipment__category")
        .filter(status__in=[Booking.Status.ACTIVE, Booking.Status.OVERDUE])
        .order_by("due_date")
    )
    open_maintenance = list(
        MaintenanceRecord.objects.select_related("equipment")
        .filter(resolved_date__isnull=True)
        .order_by("-reported_date")
    )
    overdue_rows = queries.query_overdue_bookings_report()
    utilization_rows = queries.query_equipment_utilization_report()

    # Map active booking and open maintenance by equipment_id for quick lookups
    active_by_equip: dict[int, Booking] = {}
    for b in active_bookings:
        active_by_equip.setdefault(b.equipment_id, b)

    maint_by_equip: dict[int, list[MaintenanceRecord]] = {}
    for m in open_maintenance:
        maint_by_equip.setdefault(m.equipment_id, []).append(m)

    available_items = [e for e in equipment_items if e.status == Equipment.Status.AVAILABLE]
    booked_items = [e for e in equipment_items if e.status == Equipment.Status.BOOKED]
    maint_items = [e for e in equipment_items if e.status == Equipment.Status.MAINTENANCE]
    retired_items = [e for e in equipment_items if e.status == Equipment.Status.RETIRED]

    # Attach estimated fee to overdue rows
    total_est_late_fees = Decimal("0.00")
    for row in overdue_rows:
        days = max(0, int(row.get("days_overdue", 0)))
        est_fee = (LATE_FEE_PER_DAY * Decimal(days)).quantize(Decimal("0.01"))
        row["estimated_fee"] = est_fee
        total_est_late_fees += est_fee

    member_type_counts: dict[str, int] = {}
    for m in members:
        label = m.get_membership_type_display()
        member_type_counts[label] = member_type_counts.get(label, 0) + 1

    # Total historical bookings and collected fees
    total_bookings = Booking.objects.count()
    total_collected_fees = sum(
        (Decimal(str(r["total_late_fees"] or 0)) for r in utilization_rows),
        Decimal("0.00"),
    )

    return {
        "now": now,
        "categories": categories,
        "equipment": equipment_items,
        "available_items": available_items,
        "booked_items": booked_items,
        "maint_items": maint_items,
        "retired_items": retired_items,
        "members": members,
        "member_type_counts": member_type_counts,
        "active_bookings": active_bookings,
        "active_by_equip": active_by_equip,
        "open_maintenance": open_maintenance,
        "maint_by_equip": maint_by_equip,
        "overdue_rows": overdue_rows,
        "total_est_late_fees": total_est_late_fees,
        "utilization_rows": utilization_rows,
        "total_bookings": total_bookings,
        "total_collected_fees": total_collected_fees,
        "late_fee_per_day": LATE_FEE_PER_DAY,
    }


def _format_context_for_llm(ctx: dict[str, Any]) -> str:
    """Serialize live workshop state concisely for LLM system grounding."""
    lines = [
        "You are Forge AI, the helpful, concise, safety-conscious assistant for The Forge Makerspace Equipment Booking System.",
        f"Current UTC time: {ctx['now'].strftime('%Y-%m-%d %H:%M UTC')}.",
        f"Late fee policy: Rs. {ctx['late_fee_per_day']}/day for overdue returns. All prices and replacement values are in Nepali Rupees (Rs. / NPR). Returning equipment triggers background late-fee calculation and restores status to AVAILABLE.",
        "Website routes you may suggest: Dashboard (/), Equipment (/equipment/), Book Equipment (/bookings/new/), Bookings (/bookings/), Members (/members/), Categories (/categories/), Maintenance (/maintenance/), Log Issue (/maintenance/new/), Overdue Report (/reports/overdue/), Utilization Report (/reports/utilization/).",
        "",
        f"WORKSHOP SUMMARY: {len(ctx['members'])} members, {len(ctx['categories'])} categories, "
        f"{len(ctx['equipment'])} equipment items ({len(ctx['available_items'])} available, "
        f"{len(ctx['booked_items'])} booked, {len(ctx['maint_items'])} maintenance), "
        f"{len(ctx['active_bookings'])} active/overdue bookings, {len(ctx['overdue_rows'])} overdue, "
        f"{len(ctx['open_maintenance'])} open maintenance tickets.",
        "",
        "EQUIPMENT INVENTORY:",
    ]
    for e in ctx["equipment"]:
        extra = ""
        if e.equipment_id in ctx["active_by_equip"]:
            b = ctx["active_by_equip"][e.equipment_id]
            extra = f" | Checked out to {b.member.full_name}, due {b.due_date.strftime('%Y-%m-%d')}"
        if e.equipment_id in ctx["maint_by_equip"]:
            descs = "; ".join(m.description for m in ctx["maint_by_equip"][e.equipment_id])
            extra += f" | OPEN MAINTENANCE NOTE: {descs}"
        lines.append(
            f"- [ID {e.equipment_id}] {e.name} | Category: {e.category.category_name} | "
            f"Serial: {e.serial_number} | Status: {e.status} | Replacement: Rs. {e.replacement_cost}{extra}"
        )

    lines.append("\nOVERDUE BOOKINGS:")
    if ctx["overdue_rows"]:
        for r in ctx["overdue_rows"]:
            lines.append(
                f"- Booking #{r['booking_id']}: {r['equipment_name']} ({r['category_name']}) "
                f"by {r['member_name']} ({r['member_email']}), {r['days_overdue']} day(s) overdue, "
                f"est. late fee Rs. {r['estimated_fee']}"
            )
    else:
        lines.append("- None")

    lines.append("\nOPEN MAINTENANCE TICKETS:")
    if ctx["open_maintenance"]:
        for m in ctx["open_maintenance"]:
            lines.append(f"- {m.equipment.name}: {m.description} (reported {m.reported_date.strftime('%Y-%m-%d')})")
    else:
        lines.append("- None")

    lines.append("\nTOP UTILIZATION:")
    for r in ctx["utilization_rows"][:6]:
        lines.append(
            f"- {r['equipment_name']} ({r['category_name']}): {r['total_bookings']} booking(s), "
            f"{r['late_returns']} late return(s), Rs. {r['total_late_fees']} fees"
        )

    lines.append(
        "\nInstructions: Answer accurately using ONLY the live data above for inventory/booking facts. "
        "Do NOT invent equipment or bookings. If an item has an open maintenance note even if marked AVAILABLE, warn the member before they book it. "
        "Keep answers concise, structured with clean bullet points, and prioritize safety."
    )
    return "\n".join(lines)


def _call_gemini(
    api_key: str,
    model: str,
    system_prompt: str,
    history: list[dict[str, str]],
    user_message: str,
) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    contents = []
    for msg in history[-8:]:
        role = "model" if msg.get("role") == "assistant" else "user"
        text = str(msg.get("content", "")).strip()
        if text:
            contents.append({"role": role, "parts": [{"text": text}]})
    contents.append({"role": "user", "parts": [{"text": user_message}]})

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.4, "maxOutputTokens": 700},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    candidates = data.get("candidates") or []
    if not candidates:
        raise ValueError("Empty response from Gemini API")
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts).strip()


def _call_openai_compat(
    api_key: str,
    base_url: str,
    model: str,
    system_prompt: str,
    history: list[dict[str, str]],
    user_message: str,
) -> str:
    url = base_url.rstrip("/") + "/chat/completions"
    messages = [{"role": "system", "content": system_prompt}]
    for msg in history[-8:]:
        role = "assistant" if msg.get("role") == "assistant" else "user"
        text = str(msg.get("content", "")).strip()
        if text:
            messages.append({"role": role, "content": text})
    messages.append({"role": "user", "content": user_message})

    payload = {
        "model": model,
        "messages": messages,
        "temperature": 0.4,
        "max_tokens": 700,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()


def _action(label: str, url: str, style: str = "secondary") -> dict[str, str]:
    return {"label": label, "url": url, "style": style}


def _extract_tokens(text: str) -> set[str]:
    return {
        tok for tok in re.findall(r"[a-z0-9]+", text.lower())
        if len(tok) >= 2 and tok not in STOPWORDS
    }


def _find_matching_equipment(msg_lower: str, equipment: list[Equipment]) -> list[Equipment]:
    scored = []
    msg_tokens = _extract_tokens(msg_lower)
    for item in equipment:
        name_l = item.name.lower()
        serial_l = item.serial_number.lower()
        score = 0
        if name_l in msg_lower or serial_l in msg_lower:
            score += 10
        item_tokens = {t for t in re.findall(r"[a-z0-9]+", name_l) if len(t) >= 3 and t not in {"the", "and"}}
        overlap = item_tokens & msg_tokens
        if overlap:
            score += len(overlap) * 3
        if score >= 3:
            scored.append((score, item))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored]


def _find_matching_members(msg_lower: str, members: list[Member]) -> list[Member]:
    matches = []
    for m in members:
        fn = m.first_name.lower()
        ln = m.last_name.lower()
        full = m.full_name.lower()
        if full in msg_lower or re.search(rf"\b{re.escape(fn)}\b", msg_lower) or re.search(rf"\b{re.escape(ln)}\b", msg_lower):
            matches.append(m)
    return matches


def _suggest_actions_for_text(text: str, ctx: dict[str, Any]) -> list[dict[str, str]]:
    low = text.lower()
    actions: list[dict[str, str]] = []
    seen = set()

    def add(label: str, url: str, style: str = "secondary"):
        if url not in seen and len(actions) < 4:
            seen.add(url)
            actions.append(_action(label, url, style))

    if any(k in low for k in ["overdue", "late fee"]):
        add("Overdue Report", "/reports/overdue/", "primary")
    if any(k in low for k in ["maintenance", "repair", "crack", "broken", "issue"]):
        add("Maintenance Log", "/maintenance/")
    if any(k in low for k in ["utilization", "popular", "analytics"]):
        add("Utilization Report", "/reports/utilization/")
    if any(k in low for k in ["book", "available", "reserve"]):
        add("New Booking", "/bookings/new/", "primary")
    add("Browse Equipment", "/equipment/")
    return actions


def _format_equipment_card_line(e: Equipment, ctx: dict[str, Any]) -> str:
    status_label = e.get_status_display()
    line = f"- **{e.name}** (`{e.serial_number}`) — **{status_label}** · {e.category.category_name}"
    if e.equipment_id in ctx["active_by_equip"]:
        b = ctx["active_by_equip"][e.equipment_id]
        line += f" (with {b.member.full_name}, due {b.due_date.strftime('%b %d')})"
    if e.equipment_id in ctx["maint_by_equip"]:
        line += f" ⚠️ *Open note: {ctx['maint_by_equip'][e.equipment_id][0].description}*"
    return line


def _local_reply(user_message: str, ctx: dict[str, Any]) -> dict[str, Any]:
    """Smart, offline, live-database-grounded Makerspace assistant."""
    raw = user_message.strip()
    low = raw.lower()
    tokens = _extract_tokens(low)

    # 1. Greetings / Help
    if re.fullmatch(r"(hi|hello|hey|yo|sup|good\s+(morning|afternoon|evening)|help|what can you do\??|who are you\??)[!.\s]*", low):
        avail_count = len(ctx["available_items"])
        return {
            "reply": (
                f"Hey! I'm **Forge AI**, connected live to **The Forge** database.\n\n"
                f"Right now **{avail_count} of {len(ctx['equipment'])}** machines are available, "
                f"**{len(ctx['overdue_rows'])}** booking(s) are overdue, and "
                f"**{len(ctx['open_maintenance'])}** maintenance note(s) are open.\n\n"
                f"Try asking me:\n"
                f"- *\"What equipment is available right now?\"*\n"
                f"- *\"I want to build an LED desk lamp with a wooden base\"*\n"
                f"- *\"Which bookings are overdue and what are the late fees?\"*\n"
                f"- *\"Show maintenance issues\"* or *\"Table saw safety rules\"*"
            ),
            "actions": [
                _action("New Booking", "/bookings/new/", "primary"),
                _action("Browse Equipment", "/equipment/"),
                _action("Overdue Report", "/reports/overdue/"),
            ],
            "suggestions": [
                "What's available right now?",
                "Recommend tools for an LED lamp",
                "Show overdue bookings & fees",
                "Workshop safety rules",
            ],
        }

    # 2. Specific project / tool recommendation intent
    is_project_intent = any(
        phrase in low
        for phrase in [
            "build", "make", "making", "create", "project", "recommend", "suggest tool",
            "which tool", "what tool", "diy", "want to make", "planning to", "fabricate",
            "design a", "craft", "what do i need",
        ]
    )
    matched_rules = [
        rule for rule in PROJECT_TOOL_RULES
        if any(kw in low for kw in rule["keywords"])
    ]
    if is_project_intent and matched_rules:
        sections = ["Here's a **live tool plan** for your project based on what's currently in The Forge:\n"]
        recommended_ids = set()
        safety_keys = []
        for rule in matched_rules:
            matched_eq = [
                e for e in ctx["equipment"]
                if any(h in e.category.category_name.lower() for h in rule["category_hints"])
                or any(h in e.name.lower() for h in rule["equip_hints"])
            ]
            if not matched_eq:
                continue
            sections.append(f"**{rule['label']}**")
            for e in matched_eq:
                recommended_ids.add(e.equipment_id)
                sections.append(_format_equipment_card_line(e, ctx))
            sections.append(f"  *Tip:* {rule['tip']}\n")
            if rule["safety_key"] not in safety_keys:
                safety_keys.append(rule["safety_key"])

        if recommended_ids:
            avail_recs = [e for e in ctx["equipment"] if e.equipment_id in recommended_ids and e.status == Equipment.Status.AVAILABLE and e.equipment_id not in ctx["maint_by_equip"]]
            if safety_keys:
                sections.append("**Quick Safety Reminder:**")
                for sk in safety_keys[:2]:
                    first_bullet = SAFETY_GUIDES[sk].splitlines()[1]
                    sections.append(first_bullet)
            actions = []
            if avail_recs:
                first_avail = avail_recs[0]
                actions.append(_action(f"Book {first_avail.name.split()[0]}", f"/bookings/new/?equipment={first_avail.equipment_id}", "primary"))
            actions.append(_action("View All Equipment", "/equipment/"))
            actions.append(_action("New Booking", "/bookings/new/"))
            return {
                "reply": "\n".join(sections),
                "actions": actions,
                "suggestions": [
                    f"Safety rules for {safety_keys[0]}" if safety_keys else "General safety rules",
                    "What else is available?",
                    "How do bookings & late fees work?",
                ],
            }

    # 3. Safety rules
    if any(k in low for k in ["safety", "safe", "ppe", "goggles", "gloves", "hazard", "danger", "protect", "rules", "guideline"]):
        parts = []
        if any(k in low for k in ["3d", "print", "resin", "prusa", "elegoo", "filament"]):
            parts.append(SAFETY_GUIDES["3d printing"])
        if any(k in low for k in ["wood", "saw", "dewalt", "sand", "cut", "drill"]):
            parts.append(SAFETY_GUIDES["woodworking"])
        if any(k in low for k in ["solder", "hakko", "electronic", "pcb", "circuit", "iron", "wire"]):
            parts.append(SAFETY_GUIDES["electronics"])
        if any(k in low for k in ["metal", "singing bowl", "bronze", "brass", "casting", "furnace", "patan", "anvil"]):
            parts.append(SAFETY_GUIDES["metalwork"])
        if any(k in low for k in ["textile", "loom", "dhaka", "pashmina", "felt", "hemp", "sewing"]):
            parts.append(SAFETY_GUIDES["textiles"])
        if not parts:
            parts = [SAFETY_GUIDES["general"], SAFETY_GUIDES["3d printing"], SAFETY_GUIDES["woodworking"], SAFETY_GUIDES["electronics"], SAFETY_GUIDES["metalwork"], SAFETY_GUIDES["textiles"]]
        return {
            "reply": "\n\n".join(parts),
            "actions": [
                _action("Log Safety/Maintenance Issue", "/maintenance/new/", "primary"),
                _action("View Equipment", "/equipment/"),
            ],
            "suggestions": [
                "Woodworking safety checklist",
                "Resin printer safety",
                "Any open maintenance issues?",
            ],
        }

    # 4. Overdue / Late Fees
    if re.search(r"\b(overdue|late\s+fee|late\s+fees|late\s+return|late\s+returns|late|fine|fines|penalty|past\s+due)\b", low):
        rows = ctx["overdue_rows"]
        rate = ctx["late_fee_per_day"]
        if not rows:
            reply = (
                f"Great news — **no bookings are overdue right now!**\n\n"
                f"**Policy:** Late returns accrue **Rs. {rate}/day**. When an item is returned, "
                f"our background worker automatically computes the late fee and returns the machine to `AVAILABLE`."
            )
        else:
            lines = [
                f"There are currently **{len(rows)} overdue booking(s)** (late fee rate: **Rs. {rate}/day**, "
                f"estimated accrued total: **Rs. {ctx['total_est_late_fees']}**):\n"
            ]
            for r in rows:
                lines.append(
                    f"- **{r['equipment_name']}** ({r['category_name']}) — **{r['member_name']}** "
                    f"(`{r['member_email']}`) · **{r['days_overdue']} day(s) overdue** · Est. fee: **Rs. {r['estimated_fee']}**"
                )
            lines.append(
                f"\n*Note:* Returning an item marks it `RETURNED` immediately while the background worker calculates the exact final fee and frees the equipment."
            )
            reply = "\n".join(lines)
        return {
            "reply": reply,
            "actions": [
                _action("Open Overdue Report", "/reports/overdue/", "primary"),
                _action("Manage Bookings", "/bookings/"),
            ],
            "suggestions": [
                "Show equipment utilization",
                "Who has active bookings?",
                "How do I return equipment?",
            ],
        }

    # 5. Maintenance & Open Issues
    if any(k in low for k in ["maintenance", "repair", "broken", "issue", "crack", "fix", "ticket", "out of order", "offline", "damaged"]):
        open_m = ctx["open_maintenance"]
        if not open_m:
            reply = "There are **no open maintenance tickets** right now — every logged issue has been resolved."
        else:
            lines = [f"There is **{len(open_m)} open maintenance record(s)**:\n"]
            for m in open_m:
                status_note = ""
                if m.equipment.status == Equipment.Status.AVAILABLE:
                    status_note = " *(Heads up: equipment status is currently listed as AVAILABLE — double-check before booking!)*"
                lines.append(
                    f"- **{m.equipment.name}** (`{m.equipment.serial_number}`): {m.description} "
                    f"— reported {m.reported_date.strftime('%b %d, %Y')}{status_note}"
                )
            reply = "\n".join(lines)
        return {
            "reply": reply,
            "actions": [
                _action("View Maintenance Log", "/maintenance/", "primary"),
                _action("Log New Issue", "/maintenance/new/"),
            ],
            "suggestions": [
                "What equipment is available?",
                "Show workshop safety rules",
                "Show workshop overview",
            ],
        }

    # 6. Utilization / Analytics / Stats
    if any(k in low for k in ["utilization", "popular", "most used", "most booked", "analytics", "report", "stat", "revenue", "summary", "overview", "dashboard"]):
        lines = [
            "**The Forge — Live Workshop Snapshot**\n",
            f"- **Members:** {len(ctx['members'])} ("
            + ", ".join(f"{v} {k}" for k, v in ctx["member_type_counts"].items()) + ")",
            f"- **Equipment:** {len(ctx['equipment'])} total — **{len(ctx['available_items'])} available**, "
            f"**{len(ctx['booked_items'])} booked**, **{len(ctx['maint_items'])} in maintenance**",
            f"- **Bookings:** {ctx['total_bookings']} total · **{len(ctx['active_bookings'])} active/overdue** · "
            f"**{len(ctx['overdue_rows'])} overdue now**",
            f"- **Open Maintenance Notes:** {len(ctx['open_maintenance'])}",
            f"- **Late Fees:** Rs. {ctx['total_collected_fees']} collected · Rs. {ctx['total_est_late_fees']} est. accrued",
            "\n**Equipment Utilization Breakdown:**",
        ]
        for r in ctx["utilization_rows"]:
            lines.append(
                f"- **{r['equipment_name']}** ({r['category_name']}): "
                f"**{r['total_bookings']}** booking(s), {r['late_returns']} late, Rs. {r['total_late_fees']} fees"
            )
        return {
            "reply": "\n".join(lines),
            "actions": [
                _action("Utilization Report", "/reports/utilization/", "primary"),
                _action("Overdue Report", "/reports/overdue/"),
                _action("Dashboard", "/"),
            ],
            "suggestions": [
                "What's available right now?",
                "Show overdue bookings & fees",
                "Show maintenance issues",
            ],
        }

    # 7. Specific Member Lookup
    matched_members = _find_matching_members(low, ctx["members"])
    if matched_members:
        member = matched_members[0]
        m_bookings = queries.query_member_bookings(member.member_id)
        lines = [
            f"**{member.full_name}** ({member.get_membership_type_display()} Member)",
            f"- Email: `{member.email}` · Joined: {member.join_date.strftime('%b %d, %Y')}",
            f"- Total bookings: **{len(m_bookings)}**",
        ]
        if m_bookings:
            lines.append("\n**Recent Bookings:**")
            for b in m_bookings[:5]:
                lines.append(
                    f"- **{b['equipment_name']}** ({b['category_name']}) — **{b['status']}** "
                    f"· Due {b['due_date'].strftime('%b %d, %Y')}"
                )
        else:
            lines.append("\nNo bookings recorded for this member yet.")
        return {
            "reply": "\n".join(lines),
            "actions": [
                _action(f"{member.first_name}'s Bookings", f"/members/{member.member_id}/bookings/", "primary"),
                _action("All Members", "/members/"),
            ],
            "suggestions": [
                "What's available right now?",
                "Show overdue bookings & fees",
                "How many members do we have?",
            ],
        }

    # 8. Specific Equipment Lookup
    matched_eq = _find_matching_equipment(low, ctx["equipment"])
    if matched_eq:
        lines = []
        actions = []
        for e in matched_eq[:3]:
            lines.append(f"**{e.name}** (`{e.serial_number}`)")
            lines.append(f"- **Status:** {e.get_status_display()}")
            lines.append(f"- **Category:** {e.category.category_name}")
            lines.append(f"- **Replacement Cost:** Rs. {e.replacement_cost}")
            lines.append(f"- **Purchased:** {e.purchase_date.strftime('%b %d, %Y')}")
            if e.equipment_id in ctx["active_by_equip"]:
                b = ctx["active_by_equip"][e.equipment_id]
                lines.append(f"- **Currently with:** {b.member.full_name} (due {b.due_date.strftime('%b %d, %Y %H:%M')}, status: `{b.status}`)")
            if e.equipment_id in ctx["maint_by_equip"]:
                for m in ctx["maint_by_equip"][e.equipment_id]:
                    lines.append(f"- ⚠️ **Open Maintenance Note:** {m.description} (reported {m.reported_date.strftime('%b %d, %Y')})")
            elif e.status == Equipment.Status.AVAILABLE:
                lines.append("- ✅ Ready to book right now!")
            lines.append("")
            if e.status == Equipment.Status.AVAILABLE and len(actions) < 2:
                actions.append(_action(f"Book {e.name.split()[0]}", f"/bookings/new/?equipment={e.equipment_id}", "primary"))
            actions.append(_action("Maintenance History", f"/equipment/{e.equipment_id}/maintenance/"))

        return {
            "reply": "\n".join(lines).strip(),
            "actions": actions[:3],
            "suggestions": [
                f"Safety rules for {matched_eq[0].category.category_name}",
                "What else is available?",
                "How do bookings work?",
            ],
        }

    # 9. Bookings / How to book / Return / Cancel (checked before generic 'equipment' listing)
    if any(k in low for k in ["how do i", "how to book", "booking", "bookings", "reserve", "reservation", "borrow", "checkout", "return", "cancel"]) or (
        re.search(r"\bbook\b", low) and "available" not in low
    ):
        active = ctx["active_bookings"]
        lines = [
            "**How Booking Works at The Forge:**\n",
            "1. Open **Bookings → + New Booking** (or click **Book** on any available machine in **Equipment**).",
            "2. Select the **Member**, an **AVAILABLE** machine, and a **Due Date**.",
            "3. To **Return**, click **Return** on the Bookings page — our background worker calculates any late fee (**Rs. "
            + str(ctx["late_fee_per_day"]) + "/day**) and flips the machine back to `AVAILABLE`.",
            "4. Only `ACTIVE` bookings can be **Cancelled** (which immediately releases the equipment).",
            f"\n**Live Active/Overdue Bookings ({len(active)}):**",
        ]
        if active:
            for b in active[:6]:
                lines.append(
                    f"- **{b.equipment.name}** → {b.member.full_name} (`{b.status}`, due {b.due_date.strftime('%b %d, %Y')})"
                )
        else:
            lines.append("- None active right now.")
        return {
            "reply": "\n".join(lines),
            "actions": [
                _action("+ New Booking", "/bookings/new/", "primary"),
                _action("View All Bookings", "/bookings/"),
            ],
            "suggestions": [
                "What equipment is available?",
                "Show overdue bookings & fees",
                "Workshop safety rules",
            ],
        }

    # 10. Available Equipment / Full Inventory listing
    if any(k in low for k in ["available", "free", "open", "inventory", "equipment", "machine", "printer", "tool", "what do you have", "catalog", "list"]):
        lines = [
            f"**Equipment Status** — **{len(ctx['available_items'])} available** of {len(ctx['equipment'])} total:\n"
        ]
        if ctx["available_items"]:
            lines.append("**Available Now:**")
            for e in ctx["available_items"]:
                lines.append(_format_equipment_card_line(e, ctx))
            lines.append("")
        if ctx["booked_items"]:
            lines.append("**Currently Booked:**")
            for e in ctx["booked_items"]:
                lines.append(_format_equipment_card_line(e, ctx))
            lines.append("")
        if ctx["maint_items"]:
            lines.append("**Under Maintenance:**")
            for e in ctx["maint_items"]:
                lines.append(_format_equipment_card_line(e, ctx))
        return {
            "reply": "\n".join(lines).strip(),
            "actions": [
                _action("New Booking", "/bookings/new/", "primary"),
                _action("Equipment Catalog", "/equipment/"),
            ],
            "suggestions": [
                "Recommend tools for a robot project",
                "Show open maintenance notes",
                "Show categories",
            ],
        }

    # 11. Categories
    if any(k in low for k in ["category", "categories", "department", "area", "zone", "section"]):
        lines = [f"**The Forge** organizes equipment into **{len(ctx['categories'])} categories**:\n"]
        for c in ctx["categories"]:
            c_items = [e for e in ctx["equipment"] if e.category_id == c.category_id]
            c_avail = sum(1 for e in c_items if e.status == Equipment.Status.AVAILABLE)
            desc = f" — {c.description}" if c.description else ""
            lines.append(f"- **{c.category_name}**: {len(c_items)} item(s) ({c_avail} available){desc}")
        return {
            "reply": "\n".join(lines),
            "actions": [
                _action("View Categories", "/categories/", "primary"),
                _action("Browse Equipment", "/equipment/"),
            ],
            "suggestions": [
                "What equipment is available?",
                "Recommend tools for a woodworking project",
                "Show workshop overview",
            ],
        }

    # 12. Members list / count
    if any(k in low for k in ["member", "members", "people", "who is", "students", "staff", "community"]):
        lines = [
            f"There are **{len(ctx['members'])} registered members** ("
            + ", ".join(f"{v} {k}" for k, v in ctx["member_type_counts"].items())
            + "):\n"
        ]
        for m in ctx["members"][:10]:
            lines.append(f"- **{m.full_name}** ({m.get_membership_type_display()}) — `{m.email}`")
        return {
            "reply": "\n".join(lines),
            "actions": [
                _action("Member Directory", "/members/", "primary"),
                _action("Add New Member", "/members/new/"),
            ],
            "suggestions": [
                "Show active bookings",
                "Who has overdue items?",
                "Show workshop overview",
            ],
        }

    # 13. Fallback — match any rule softly if user typed a project keyword without "build/make"
    if matched_rules:
        rule = matched_rules[0]
        matched_eq = [
            e for e in ctx["equipment"]
            if any(h in e.category.category_name.lower() for h in rule["category_hints"])
            or any(h in e.name.lower() for h in rule["equip_hints"])
        ]
        if matched_eq:
            lines = [f"Related to **{rule['label']}**, here's what we currently have:\n"]
            for e in matched_eq:
                lines.append(_format_equipment_card_line(e, ctx))
            lines.append(f"\n*Tip:* {rule['tip']}")
            return {
                "reply": "\n".join(lines),
                "actions": [
                    _action("New Booking", "/bookings/new/", "primary"),
                    _action("Browse Equipment", "/equipment/"),
                ],
                "suggestions": [
                    f"Safety rules for {rule['safety_key']}",
                    "What else is available?",
                    "Show workshop overview",
                ],
            }

    # 14. General helpful fallback
    return {
        "reply": (
            f"I searched the live Forge database for *\"{raw}\"* and didn't find an exact match — "
            f"here's what I can help with right away:\n\n"
            f"- **Live Availability:** {len(ctx['available_items'])} of {len(ctx['equipment'])} items ready to book\n"
            f"- **Overdue & Fees:** {len(ctx['overdue_rows'])} overdue booking(s) (Rs. {ctx['late_fee_per_day']}/day policy)\n"
            f"- **Maintenance:** {len(ctx['open_maintenance'])} open repair note(s)\n"
            f"- **Project Planning:** Tell me what you want to build and I'll recommend tools & safety gear!\n\n"
            f"*(Tip: Set `GEMINI_API_KEY` or `OPENAI_API_KEY` in the server environment to upgrade from the built-in Live-DB engine to full generative LLM responses.)*"
        ),
        "actions": [
            _action("Browse Equipment", "/equipment/", "primary"),
            _action("Workshop Dashboard", "/"),
            _action("Open AI Hub", "/assistant/"),
        ],
        "suggestions": [
            "What's available right now?",
            "Show workshop overview",
            "Recommend tools for a custom lamp",
            "Show overdue bookings & fees",
        ],
    }


def generate_chat_reply(
    user_message: str,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """
    Main entrypoint for the chat API.
    Uses configured LLM (Gemini / OpenAI-compatible) grounded with live DB data,
    or falls back seamlessly to the built-in Live-DB engine.
    """
    history = history or []
    ctx = build_workshop_context()
    engine_info = get_engine_info()
    fallback_note = None

    if engine_info["mode"] == "llm":
        system_prompt = _format_context_for_llm(ctx)
        try:
            if engine_info["provider"] == "gemini":
                api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY", "")
                reply_text = _call_gemini(api_key, engine_info["model"], system_prompt, history, user_message)
            else:
                api_key = os.environ.get("OPENAI_API_KEY", "")
                base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
                reply_text = _call_openai_compat(api_key, base_url, engine_info["model"], system_prompt, history, user_message)

            if reply_text:
                return {
                    "reply": reply_text,
                    "actions": _suggest_actions_for_text(reply_text + " " + user_message, ctx),
                    "suggestions": [
                        "What's available right now?",
                        "Show overdue bookings & fees",
                        "Any maintenance issues?",
                    ],
                    "engine": engine_info["provider"],
                    "model": engine_info["model"],
                    "label": engine_info["label"],
                    "timestamp": ctx["now"].isoformat(),
                }
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, json.JSONDecodeError) as exc:
            fallback_note = f"Live LLM unavailable ({exc.__class__.__name__}); answered using Forge Live-DB Engine."

    local = _local_reply(user_message, ctx)
    result = {
        "reply": local["reply"],
        "actions": local.get("actions", []),
        "suggestions": local.get("suggestions", []),
        "engine": "local",
        "model": "forge-db-v2",
        "label": "Forge Live-DB Engine",
        "timestamp": ctx["now"].isoformat(),
    }
    if fallback_note:
        result["note"] = fallback_note
    return result
