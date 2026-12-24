import json

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .engine import build_workshop_context, generate_chat_reply, get_engine_info
from .serializers import ChatRequestSerializer


@ensure_csrf_cookie
def assistant_view(request):
    """Full-page Forge AI Assistant Hub."""
    ctx = build_workshop_context()
    engine = get_engine_info()
    return render(
        request,
        "chatbot/assistant.html",
        {
            "engine": engine,
            "stats": {
                "total_equipment": len(ctx["equipment"]),
                "available": len(ctx["available_items"]),
                "booked": len(ctx["booked_items"]),
                "maintenance": len(ctx["maint_items"]),
                "overdue": len(ctx["overdue_rows"]),
                "open_tickets": len(ctx["open_maintenance"]),
                "members": len(ctx["members"]),
                "late_fee_per_day": ctx["late_fee_per_day"],
            },
            "equipment_items": ctx["equipment"],
            "initial_prompt": request.GET.get("q", ""),
        },
    )


@require_POST
def chatbot_view(request):
    """JSON chat endpoint grounded in live makerspace database state."""
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    serializer = ChatRequestSerializer(data=payload)
    if not serializer.is_valid():
        return JsonResponse({"error": "Please enter a valid message.", "details": serializer.errors}, status=400)

    user_message = serializer.validated_data["message"]
    history = serializer.validated_data.get("history", [])
    result = generate_chat_reply(user_message, history=history)
    return JsonResponse(result)


@require_GET
def chatbot_status_view(request):
    """Returns active AI engine metadata and live workshop pulse counts."""
    ctx = build_workshop_context()
    engine = get_engine_info()
    return JsonResponse(
        {
            "engine": engine,
            "pulse": {
                "members": len(ctx["members"]),
                "categories": len(ctx["categories"]),
                "equipment_total": len(ctx["equipment"]),
                "equipment_available": len(ctx["available_items"]),
                "equipment_booked": len(ctx["booked_items"]),
                "equipment_maintenance": len(ctx["maint_items"]),
                "active_bookings": len(ctx["active_bookings"]),
                "overdue_bookings": len(ctx["overdue_rows"]),
                "open_maintenance": len(ctx["open_maintenance"]),
                "late_fee_per_day": str(ctx["late_fee_per_day"]),
            },
        }
    )
