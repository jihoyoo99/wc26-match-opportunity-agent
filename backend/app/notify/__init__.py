"""Notification.

Notifier interface; EmailNotifier (SMTP) ships in v1. SmsNotifier is a future
drop-in behind the same interface. render_digest turns ranked opportunities
into an email (subject + text + HTML) with the honest pricing caveats.
"""

from app.notify.notifier import EmailNotifier, Notifier
from app.notify.render import RenderedDigest, render_digest

__all__ = ["EmailNotifier", "Notifier", "RenderedDigest", "render_digest"]
