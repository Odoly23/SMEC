from django.urls import reverse
from django.utils import timezone
from rest_framework.authentication import BasicAuthentication, SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Channel, Notification
from .services import render_notification

LATEST_LIMIT = 8


class APINotifBadge(APIView):
    """Number of unread notifications for the signed-in user. The navbar polls this."""

    authentication_classes = [SessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, format=None):
        unread = Notification.objects.filter(
            recipient=request.user, channel=Channel.IN_APP, read_at__isnull=True,
        ).count()
        return Response({"value": unread})


class APINotifLatest(APIView):
    """Latest notifications for the navbar dropdown."""

    authentication_classes = [SessionAuthentication, BasicAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, format=None):
        results = []
        latest = Notification.objects.filter(recipient=request.user, channel=Channel.IN_APP)[:LATEST_LIMIT]
        for notification in latest:
            title, message = render_notification(notification)
            results.append({
                "id": notification.pk,
                "title": title,
                "message": message,
                "time": timezone.localtime(notification.created_at).strftime("%d %b %H:%M"),
                "is_read": notification.is_read,
                "open_url": reverse("notifications:open", args=[notification.pk]),
            })
        return Response({"results": results})
