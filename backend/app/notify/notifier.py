"""Notifier interface + the v1 EmailNotifier (SMTP).

EmailNotifier sends over SMTP with STARTTLS. The smtp_factory seam lets tests
inject a fake transport instead of opening a real connection. SmsNotifier is a
future drop-in behind the same Notifier interface.
"""

from __future__ import annotations

import smtplib
from abc import ABC, abstractmethod
from email.message import EmailMessage

from app.config import Settings


class Notifier(ABC):
    @abstractmethod
    def send(self, subject: str, html: str, text: str, to: str) -> None: ...


class EmailNotifier(Notifier):
    def __init__(
        self,
        host: str,
        port: int,
        user: str | None,
        password: str | None,
        *,
        use_tls: bool = True,
        smtp_factory=smtplib.SMTP,
    ) -> None:
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.use_tls = use_tls
        self._smtp_factory = smtp_factory

    @classmethod
    def from_settings(cls, settings: Settings) -> EmailNotifier | None:
        """Build from env settings, or None if no SMTP host is configured."""
        if not settings.smtp_host:
            return None
        return cls(settings.smtp_host, settings.smtp_port, settings.smtp_user, settings.smtp_pass)

    def send(self, subject: str, html: str, text: str, to: str) -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.user or "noreply@worldcup-agent.local"
        msg["To"] = to
        msg.set_content(text)
        msg.add_alternative(html, subtype="html")

        with self._smtp_factory(self.host, self.port) as smtp:
            if self.use_tls:
                smtp.starttls()
            if self.user and self.password:
                smtp.login(self.user, self.password)
            smtp.send_message(msg)
