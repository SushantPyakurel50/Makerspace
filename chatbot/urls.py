from django.urls import path
from .views import chatbot_status_view, chatbot_view

urlpatterns = [
    path("api/chat/", chatbot_view, name="chatbot_api"),
    path("api/status/", chatbot_status_view, name="chatbot_status"),
]
