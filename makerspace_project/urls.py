from django.contrib import admin
from django.urls import path, include
from chatbot.views import assistant_view

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("inventory.api_urls")),   # REST API (JSON, DTOs)
    path("", include("inventory.web_urls")),        # Web GUI (HTML templates)
    path("assistant/", assistant_view, name="assistant"),  # Full-page Forge AI Hub
    path("chat/", include("chatbot.urls")),         # AI Assistant JSON API
]
