import re

from django import forms
from django.conf import settings
from django.utils.translation import gettext_lazy as _

from .models import NotificationPreference

CHAT_ID_PATTERN = re.compile(r"-?\d{1,20}")


class NotificationPreferenceForm(forms.ModelForm):
    class Meta:
        model = NotificationPreference
        fields = ["email_enabled", "telegram_enabled", "telegram_chat_id"]
        labels = {
            "email_enabled": _("Send notifications by email"),
            "telegram_enabled": _("Send notifications by Telegram"),
            "telegram_chat_id": _("Telegram chat ID"),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_telegram_chat_id(self):
        value = (self.cleaned_data.get("telegram_chat_id") or "").strip()
        if value and not CHAT_ID_PATTERN.fullmatch(value):
            raise forms.ValidationError(_("The chat ID is a number, for example 123456789."))
        return value

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("email_enabled") and not self.user.email:
            self.add_error("email_enabled", _("Add an email address to your account first."))
        if cleaned.get("telegram_enabled"):
            if not cleaned.get("telegram_chat_id"):
                self.add_error("telegram_chat_id", _("Enter your chat ID to receive Telegram messages."))
            if not settings.TELEGRAM_BOT_TOKEN:
                self.add_error("telegram_enabled", _("Telegram is not set up on this server yet."))
        return cleaned
