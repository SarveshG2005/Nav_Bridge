"""
alert_system.py
---------------
In-app threshold alerting and optional Gmail SMTP email notifications.

No paid API required — uses Python's built-in smtplib with a Gmail
App Password (free, generated in Google Account → Security → App Passwords).

Usage:
    from alert_system import AlertSystem, AlertRule, AlertLevel
    system = AlertSystem(email_cfg=EmailConfig(...))  # email optional
    system.add_default_rules()
    triggered = system.evaluate(metrics)
    system.send_email_alerts(triggered)
"""

import smtplib
import os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Callable
from enum import Enum
from dotenv import load_dotenv

load_dotenv()


class AlertLevel(str, Enum):
    INFO     = "info"
    WARNING  = "warning"
    CRITICAL = "critical"


@dataclass
class AlertRule:
    name:        str
    metric_key:  str                     # Key in the metrics dict to check
    threshold:   float
    operator:    str                     # '>', '<', '>=', '<='
    level:       AlertLevel
    message_tpl: str                     # e.g. "Delay {value:.1f}h exceeds {threshold}h"
    cooldown_minutes: int = 30           # Min minutes between repeated alerts


@dataclass
class TriggeredAlert:
    rule_name:   str
    level:       AlertLevel
    message:     str
    value:       float
    threshold:   float
    triggered_at: str                    # ISO datetime string


@dataclass
class EmailConfig:
    sender_email:    str
    sender_password: str                 # Gmail App Password
    recipient_email: str
    smtp_host:       str = "smtp.gmail.com"
    smtp_port:       int = 587


class AlertSystem:
    """
    Evaluates metric values against configurable rules,
    maintains an in-app alert history, and optionally sends Gmail emails.
    """

    def __init__(self, email_cfg: Optional[EmailConfig] = None):
        self.rules:   List[AlertRule]      = []
        self.history: List[TriggeredAlert] = []
        self.email_cfg = email_cfg
        self._last_alerted: Dict[str, datetime] = {}

    # ------------------------------------------------------------------
    # Rule management
    # ------------------------------------------------------------------

    def add_rule(self, rule: AlertRule) -> None:
        self.rules.append(rule)

    def add_default_rules(self) -> None:
        """Add sensible default maritime alert rules."""
        defaults = [
            AlertRule(
                name="High predicted delay",
                metric_key="predicted_delay",
                threshold=6.0,
                operator=">=",
                level=AlertLevel.WARNING,
                message_tpl="Predicted delay {value:.1f} h exceeds {threshold:.0f} h threshold.",
                cooldown_minutes=60,
            ),
            AlertRule(
                name="Critical predicted delay",
                metric_key="predicted_delay",
                threshold=12.0,
                operator=">=",
                level=AlertLevel.CRITICAL,
                message_tpl="CRITICAL: Predicted delay {value:.1f} h — major schedule impact.",
                cooldown_minutes=120,
            ),
            AlertRule(
                name="Severe weather",
                metric_key="weather_score",
                threshold=75.0,
                operator=">=",
                level=AlertLevel.CRITICAL,
                message_tpl="Severe weather score {value:.1f}/100 — consider holding position.",
                cooldown_minutes=60,
            ),
            AlertRule(
                name="Elevated weather",
                metric_key="weather_score",
                threshold=50.0,
                operator=">=",
                level=AlertLevel.WARNING,
                message_tpl="Elevated weather score {value:.1f}/100 — monitor conditions closely.",
                cooldown_minutes=30,
            ),
            AlertRule(
                name="High route risk",
                metric_key="route_risk",
                threshold=70.0,
                operator=">=",
                level=AlertLevel.WARNING,
                message_tpl="Route risk score {value:.1f}/100 — consider rerouting.",
                cooldown_minutes=60,
            ),
            AlertRule(
                name="Ship stopped",
                metric_key="ship_speed",
                threshold=1.0,
                operator="<",
                level=AlertLevel.INFO,
                message_tpl="Ship speed {value:.1f} kn — vessel appears stopped or holding.",
                cooldown_minutes=30,
            ),
            AlertRule(
                name="Piracy zone entered",
                metric_key="piracy_zone_count",
                threshold=0.5,
                operator=">",
                level=AlertLevel.CRITICAL,
                message_tpl="Route passes through {value:.0f} known risk zone(s) — review security protocols.",
                cooldown_minutes=120,
            ),
            AlertRule(
                name="Low distance remaining",
                metric_key="distance_remaining",
                threshold=200.0,
                operator="<=",
                level=AlertLevel.INFO,
                message_tpl="Approaching destination — {value:.0f} nm remaining.",
                cooldown_minutes=60,
            ),
        ]
        for rule in defaults:
            self.add_rule(rule)

    def clear_rules(self) -> None:
        self.rules = []

    # ------------------------------------------------------------------
    # Evaluation
    # ------------------------------------------------------------------

    def _compare(self, value: float, operator: str, threshold: float) -> bool:
        ops = {
            ">":  value >  threshold,
            "<":  value <  threshold,
            ">=": value >= threshold,
            "<=": value <= threshold,
            "==": value == threshold,
        }
        return ops.get(operator, False)

    def evaluate(self, metrics: Dict[str, float]) -> List[TriggeredAlert]:
        """
        Evaluate all rules against provided metrics.

        Args:
            metrics: Dict mapping metric_key → current float value.
                     Expected keys: predicted_delay, weather_score, route_risk,
                                    ship_speed, distance_remaining, piracy_zone_count

        Returns:
            List of TriggeredAlert objects for rules that fired (respecting cooldowns).
        """
        triggered = []
        now = datetime.utcnow()

        for rule in self.rules:
            value = metrics.get(rule.metric_key)
            if value is None:
                continue

            if not self._compare(value, rule.operator, rule.threshold):
                continue

            # Cooldown check
            last = self._last_alerted.get(rule.name)
            if last and (now - last) < timedelta(minutes=rule.cooldown_minutes):
                continue

            message = rule.message_tpl.format(value=value, threshold=rule.threshold)
            alert = TriggeredAlert(
                rule_name    = rule.name,
                level        = rule.level,
                message      = message,
                value        = value,
                threshold    = rule.threshold,
                triggered_at = now.isoformat(),
            )
            triggered.append(alert)
            self.history.append(alert)
            self._last_alerted[rule.name] = now

        # Sort: critical first
        level_order = {AlertLevel.CRITICAL: 0, AlertLevel.WARNING: 1, AlertLevel.INFO: 2}
        triggered.sort(key=lambda a: level_order.get(a.level, 3))
        return triggered

    # ------------------------------------------------------------------
    # History
    # ------------------------------------------------------------------

    def get_history(self, limit: int = 50) -> List[TriggeredAlert]:
        """Return recent alert history, newest first."""
        return list(reversed(self.history[-limit:]))

    def clear_history(self) -> None:
        self.history = []

    # ------------------------------------------------------------------
    # Email via Gmail SMTP
    # ------------------------------------------------------------------

    def send_email_alerts(
        self,
        triggered: List[TriggeredAlert],
        route_info: str = "",
        only_critical: bool = False,
    ) -> Dict[str, bool]:
        """
        Send an email for each triggered alert (or one combined email).

        Args:
            triggered:     List of TriggeredAlert objects from evaluate().
            route_info:    Optional route description for email subject context.
            only_critical: If True, only email CRITICAL alerts.

        Returns:
            Dict mapping alert rule_name → True (sent) / False (failed/skipped).
        """
        if not self.email_cfg:
            return {}

        results = {}
        alerts_to_send = [
            a for a in triggered
            if not only_critical or a.level == AlertLevel.CRITICAL
        ]

        if not alerts_to_send:
            return {}

        # Build one combined email for all triggered alerts
        subject = self._build_subject(alerts_to_send, route_info)
        body    = self._build_body(alerts_to_send, route_info)

        try:
            self._send_smtp(subject, body)
            for alert in alerts_to_send:
                results[alert.rule_name] = True
        except Exception as e:
            for alert in alerts_to_send:
                results[alert.rule_name] = False
            results["_error"] = str(e)

        return results

    def _build_subject(self, alerts: List[TriggeredAlert], route_info: str) -> str:
        has_critical = any(a.level == AlertLevel.CRITICAL for a in alerts)
        prefix = "🚨 CRITICAL" if has_critical else "⚠️ WARNING"
        route  = f" | {route_info}" if route_info else ""
        return f"{prefix} — Maritime AI Dashboard Alert{route}"

    def _build_body(self, alerts: List[TriggeredAlert], route_info: str) -> str:
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
        lines = [
            f"Maritime AI Dashboard — Alert Notification",
            f"Generated: {now}",
            f"Route: {route_info}" if route_info else "",
            "",
            "=" * 60,
            "TRIGGERED ALERTS",
            "=" * 60,
        ]
        for alert in alerts:
            ts = alert.triggered_at[:19].replace("T", " ")
            lines += [
                f"",
                f"[{alert.level.value.upper()}] {alert.rule_name}",
                f"Time: {ts} UTC",
                f"Message: {alert.message}",
                f"Value: {alert.value:.2f} | Threshold: {alert.threshold:.2f}",
                "-" * 40,
            ]
        lines += [
            "",
            "Log in to your Maritime AI Dashboard for full details.",
            "This is an automated notification — do not reply.",
        ]
        return "\n".join(l for l in lines if l is not None)

    def _send_smtp(self, subject: str, body: str) -> None:
        cfg = self.email_cfg
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = cfg.sender_email
        msg["To"]      = cfg.recipient_email
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=10) as server:
            server.ehlo()
            server.starttls()
            server.login(cfg.sender_email, cfg.sender_password)
            server.sendmail(cfg.sender_email, cfg.recipient_email, msg.as_string())

    def test_email_connection(self) -> tuple:
        """
        Test Gmail SMTP connectivity without sending a real alert.

        Returns:
            (success: bool, message: str)
        """
        if not self.email_cfg:
            return False, "No email configuration provided."
        try:
            self._send_smtp(
                subject="Maritime AI Dashboard — Test Connection",
                body="This is a test email to confirm SMTP is working correctly.",
            )
            return True, f"Test email sent successfully to {self.email_cfg.recipient_email}"
        except smtplib.SMTPAuthenticationError:
            return False, "Authentication failed. Check your Gmail App Password."
        except smtplib.SMTPConnectError:
            return False, "Could not connect to Gmail SMTP. Check your internet connection."
        except Exception as e:
            return False, f"Failed: {str(e)}"


def build_email_config_from_env() -> Optional[EmailConfig]:
    """
    Build EmailConfig from environment variables.
    Returns None if any required variable is missing.

    Required .env keys:
        ALERT_EMAIL_FROM     — your Gmail address
        GMAIL_APP_PASSWORD   — 16-char Gmail App Password
        ALERT_EMAIL_TO       — recipient address
    """
    sender   = os.getenv("ALERT_EMAIL_FROM", "").strip()
    password = os.getenv("GMAIL_APP_PASSWORD", "").strip()
    recipient = os.getenv("ALERT_EMAIL_TO", "").strip()

    if not sender or not password or not recipient:
        return None

    return EmailConfig(
        sender_email    = sender,
        sender_password = password,
        recipient_email = recipient,
    )
