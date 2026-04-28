"""
pdf_report.py
-------------
Generates a professional PDF voyage report using reportlab (free, no API key).

Usage:
    from pdf_report import generate_voyage_report
    pdf_bytes = generate_voyage_report(report_data)
    # In Streamlit:
    st.download_button("Download PDF", pdf_bytes, "voyage_report.pdf", "application/pdf")
"""

import io
from datetime import datetime
from typing import Dict, Any, List, Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether,
)
from reportlab.platypus import PageBreak


# ── Colour palette ────────────────────────────────────────────────────────────
NAVY      = colors.HexColor("#0C2340")
BLUE      = colors.HexColor("#185FA5")
LIGHT_BLUE= colors.HexColor("#E6F1FB")
AMBER     = colors.HexColor("#BA7517")
RED       = colors.HexColor("#A32D2D")
GREEN     = colors.HexColor("#3B6D11")
MID_GRAY  = colors.HexColor("#888780")
LIGHT_GRAY= colors.HexColor("#F1EFE8")
WHITE     = colors.white
BLACK     = colors.black


def _styles():
    base = getSampleStyleSheet()
    custom = {
        "ReportTitle": ParagraphStyle(
            "ReportTitle", parent=base["Title"],
            fontSize=22, textColor=WHITE, spaceAfter=4,
            alignment=TA_CENTER, fontName="Helvetica-Bold",
        ),
        "ReportSubtitle": ParagraphStyle(
            "ReportSubtitle", parent=base["Normal"],
            fontSize=11, textColor=LIGHT_BLUE, spaceAfter=2,
            alignment=TA_CENTER, fontName="Helvetica",
        ),
        "SectionHeading": ParagraphStyle(
            "SectionHeading", parent=base["Heading2"],
            fontSize=13, textColor=NAVY, spaceBefore=14, spaceAfter=6,
            fontName="Helvetica-Bold", borderPad=0,
        ),
        "Body": ParagraphStyle(
            "Body", parent=base["Normal"],
            fontSize=9.5, textColor=BLACK, leading=14,
            fontName="Helvetica",
        ),
        "BodySmall": ParagraphStyle(
            "BodySmall", parent=base["Normal"],
            fontSize=8.5, textColor=MID_GRAY, leading=12,
            fontName="Helvetica",
        ),
        "MetricLabel": ParagraphStyle(
            "MetricLabel", parent=base["Normal"],
            fontSize=8, textColor=MID_GRAY, leading=10,
            fontName="Helvetica", alignment=TA_CENTER,
        ),
        "MetricValue": ParagraphStyle(
            "MetricValue", parent=base["Normal"],
            fontSize=14, textColor=NAVY, leading=16,
            fontName="Helvetica-Bold", alignment=TA_CENTER,
        ),
        "AlertCritical": ParagraphStyle(
            "AlertCritical", parent=base["Normal"],
            fontSize=9, textColor=RED, leading=13, fontName="Helvetica-Bold",
        ),
        "AlertWarning": ParagraphStyle(
            "AlertWarning", parent=base["Normal"],
            fontSize=9, textColor=AMBER, leading=13, fontName="Helvetica",
        ),
        "AlertInfo": ParagraphStyle(
            "AlertInfo", parent=base["Normal"],
            fontSize=9, textColor=BLUE, leading=13, fontName="Helvetica",
        ),
        "TableHeader": ParagraphStyle(
            "TableHeader", parent=base["Normal"],
            fontSize=9, textColor=WHITE, fontName="Helvetica-Bold", alignment=TA_CENTER,
        ),
        "TableCell": ParagraphStyle(
            "TableCell", parent=base["Normal"],
            fontSize=8.5, textColor=BLACK, fontName="Helvetica", alignment=TA_CENTER,
        ),
        "Footer": ParagraphStyle(
            "Footer", parent=base["Normal"],
            fontSize=7.5, textColor=MID_GRAY, alignment=TA_CENTER, fontName="Helvetica",
        ),
    }
    return custom


def _metric_box(label: str, value: str, styles) -> Table:
    """Single metric card (label over bold value)."""
    data = [
        [Paragraph(label, styles["MetricLabel"])],
        [Paragraph(value, styles["MetricValue"])],
    ]
    t = Table(data, colWidths=[42 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND",  (0, 0), (-1, -1), LIGHT_BLUE),
        ("ROUNDEDCORNERS", [4]),
        ("BOX",         (0, 0), (-1, -1), 0.5, BLUE),
        ("TOPPADDING",  (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING",(0, 0), (-1, -1), 4),
    ]))
    return t


def _metrics_row(metrics: List[tuple], styles) -> Table:
    """
    Render a row of metric boxes.
    metrics = list of (label, value) tuples — max 5 per row.
    """
    boxes = [_metric_box(lbl, val, styles) for lbl, val in metrics]
    t = Table([boxes], colWidths=[44 * mm] * len(boxes), hAlign="LEFT")
    t.setStyle(TableStyle([
        ("VALIGN",      (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING",(0, 0), (-1, -1), 3),
    ]))
    return t


def _data_table(headers: List[str], rows: List[List[str]], styles) -> Table:
    """Styled data table with header row."""
    col_w = (175 * mm) / max(len(headers), 1)
    col_widths = [col_w] * len(headers)

    header_row = [Paragraph(h, styles["TableHeader"]) for h in headers]
    data_rows  = [[Paragraph(str(cell), styles["TableCell"]) for cell in row] for row in rows]
    all_rows   = [header_row] + data_rows

    t = Table(all_rows, colWidths=col_widths, repeatRows=1)
    style = [
        ("BACKGROUND",   (0, 0), (-1, 0),  NAVY),
        ("TEXTCOLOR",    (0, 0), (-1, 0),  WHITE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT_GRAY]),
        ("GRID",         (0, 0), (-1, -1), 0.4, MID_GRAY),
        ("TOPPADDING",   (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 5),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
    ]
    t.setStyle(TableStyle(style))
    return t


def generate_voyage_report(report_data: Dict[str, Any]) -> bytes:
    """
    Generate a PDF voyage report and return it as bytes.

    Args:
        report_data: Dict with the following keys (all optional with defaults):
            route_from         str   — Departure port name
            route_to           str   — Destination port name
            vessel_type        str   — e.g. "Container Ship"
            generated_at       str   — ISO datetime string (defaults to now)
            distance_nm        float
            effective_speed    float — knots
            voyage_hours       float
            eta                str   — e.g. "14 Apr 2025 08:30"
            predicted_delay    float — hours
            weather_score      float — 0–100
            weather_condition  str
            route_risk         float — 0–100
            recommendation     str   — e.g. "continue_route"
            cargo_type         str
            cargo_tonnes       float
            load_factor_pct    float
            fuel_rate_tpd      float
            total_fuel_t       float
            co2_tonnes         float
            fuel_cost_usd      float
            weather_penalty_pct float
            slow_steam_saving  dict  — {fuel_saved_tonnes, cost_saved_usd, extra_hours}
            port_stops         list  — [{port, reason, duration_hours}]
            schedule           list  — [{Port, Arrival (UTC), Departure (UTC), Reason}]
            maintenance_alerts list  — [{severity, message}]
            crew_reports       list  — [{Name, Rank, Work hrs/7d, Rest hrs/7d, Compliant}]
            risk_zones         list  — [{name, severity, description}]
            ai_insight         str   — Gemini AI report text
            voyage_history_stats dict — {total_voyages, avg_delay_hrs, on_time_pct, total_fuel_t}

    Returns:
        PDF file contents as bytes.
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm,
        title="Maritime AI Voyage Report",
        author="Maritime AI Dashboard",
    )

    styles = _styles()
    W = 175 * mm  # usable width
    story = []

    # ── HEADER BANNER ────────────────────────────────────────────────────────
    route_from = report_data.get("route_from", "—")
    route_to   = report_data.get("route_to",   "—")
    generated  = report_data.get("generated_at", datetime.utcnow().isoformat())[:19].replace("T", " ")

    banner_data = [[
        Paragraph("MARITIME AI DASHBOARD", styles["ReportTitle"]),
    ], [
        Paragraph(f"Voyage Report: {route_from} → {route_to}", styles["ReportSubtitle"]),
    ], [
        Paragraph(f"Generated: {generated} UTC", styles["ReportSubtitle"]),
    ]]
    banner = Table(banner_data, colWidths=[W])
    banner.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, -1), NAVY),
        ("TOPPADDING",   (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
        ("LEFTPADDING",  (0, 0), (-1, -1), 12),
        ("RIGHTPADDING", (0, 0), (-1, -1), 12),
    ]))
    story.append(banner)
    story.append(Spacer(1, 10))

    # ── KEY METRICS ROW ──────────────────────────────────────────────────────
    story.append(Paragraph("Voyage summary", styles["SectionHeading"]))
    story.append(_metrics_row([
        ("Distance",  f"{report_data.get('distance_nm', 0):.0f} nm"),
        ("Speed",     f"{report_data.get('effective_speed', 0):.1f} kn"),
        ("Voyage time", f"{report_data.get('voyage_hours', 0):.0f} h"),
        ("Delay",     f"{report_data.get('predicted_delay', 0):.1f} h"),
    ], styles))
    story.append(Spacer(1, 6))
    story.append(_metrics_row([
        ("Weather score", f"{report_data.get('weather_score', 0):.1f}/100"),
        ("Route risk",    f"{report_data.get('route_risk', 0):.1f}/100"),
        ("ETA",           str(report_data.get("eta", "—"))),
        ("Vessel type",   str(report_data.get("vessel_type", "—"))),
    ], styles))
    story.append(Spacer(1, 8))

    # Recommendation badge
    rec_raw   = report_data.get("recommendation", "continue_route")
    rec_label = rec_raw.replace("_", " ").title()
    rec_color = {"continue_route": GREEN, "alternate_route": AMBER, "hold_position": RED}.get(rec_raw, BLUE)
    rec_data  = [[Paragraph(f"AI Recommendation: {rec_label}", ParagraphStyle(
        "RecBadge", fontSize=11, textColor=WHITE, fontName="Helvetica-Bold", alignment=TA_CENTER
    ))]]
    rec_table = Table(rec_data, colWidths=[W])
    rec_table.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, -1), rec_color),
        ("TOPPADDING",   (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 7),
    ]))
    story.append(rec_table)
    story.append(Spacer(1, 10))
    story.append(HRFlowable(width=W, thickness=0.5, color=MID_GRAY))

    # ── CARGO ────────────────────────────────────────────────────────────────
    story.append(Paragraph("Cargo details", styles["SectionHeading"]))
    story.append(_metrics_row([
        ("Cargo type",    str(report_data.get("cargo_type", "—"))),
        ("Cargo weight",  f"{report_data.get('cargo_tonnes', 0):,.0f} t"),
        ("Load factor",   f"{report_data.get('load_factor_pct', 0):.1f}%"),
    ], styles))
    story.append(Spacer(1, 10))

    # ── FUEL & EMISSIONS ─────────────────────────────────────────────────────
    story.append(HRFlowable(width=W, thickness=0.5, color=MID_GRAY))
    story.append(Paragraph("Fuel & emissions", styles["SectionHeading"]))
    story.append(_metrics_row([
        ("Burn rate",   f"{report_data.get('fuel_rate_tpd', 0):.1f} t/day"),
        ("Total fuel",  f"{report_data.get('total_fuel_t', 0):.1f} t"),
        ("CO2 emitted", f"{report_data.get('co2_tonnes', 0):.1f} t"),
        ("Fuel cost",   f"${report_data.get('fuel_cost_usd', 0):,.0f}"),
    ], styles))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        f"Weather adds <b>{report_data.get('weather_penalty_pct', 0):.1f}%</b> extra fuel consumption.",
        styles["Body"]
    ))
    ss = report_data.get("slow_steam_saving")
    if ss:
        story.append(Paragraph(
            f"Slow steaming opportunity: save <b>{ss.get('fuel_saved_tonnes', 0):.1f} t</b> fuel "
            f"(<b>${ss.get('cost_saved_usd', 0):,.0f}</b>) at cost of "
            f"<b>{ss.get('extra_hours', 0):.1f} extra hours</b>.",
            styles["Body"]
        ))
    story.append(Spacer(1, 10))

    # ── PORT STOPS & SCHEDULE ─────────────────────────────────────────────────
    schedule = report_data.get("schedule", [])
    if schedule:
        story.append(HRFlowable(width=W, thickness=0.5, color=MID_GRAY))
        story.append(Paragraph("Voyage schedule", styles["SectionHeading"]))
        headers = ["Port", "Arrival (UTC)", "Departure (UTC)", "Duration", "Reason"]
        rows = [
            [
                e.get("Port", "—"), e.get("Arrival (UTC)", "—"),
                e.get("Departure (UTC)", "—"), e.get("Stop duration", "—"),
                e.get("Reason", "—"),
            ]
            for e in schedule
        ]
        story.append(_data_table(headers, rows, styles))
        story.append(Spacer(1, 10))

    # ── RISK ZONES ───────────────────────────────────────────────────────────
    risk_zones = report_data.get("risk_zones", [])
    if risk_zones:
        story.append(HRFlowable(width=W, thickness=0.5, color=MID_GRAY))
        story.append(Paragraph("Maritime risk zones on route", styles["SectionHeading"]))
        for zone in risk_zones:
            sev   = zone.get("severity", "moderate").upper()
            name  = zone.get("name", "Unknown zone")
            desc  = zone.get("description", "")
            sty   = styles["AlertCritical"] if sev == "CRITICAL" else (
                    styles["AlertWarning"]  if sev == "HIGH" else styles["AlertInfo"])
            story.append(Paragraph(f"[{sev}] {name} — {desc}", sty))
        story.append(Spacer(1, 10))

    # ── MAINTENANCE ALERTS ───────────────────────────────────────────────────
    maint_alerts = report_data.get("maintenance_alerts", [])
    if maint_alerts:
        story.append(HRFlowable(width=W, thickness=0.5, color=MID_GRAY))
        story.append(Paragraph("Maintenance alerts", styles["SectionHeading"]))
        for alert in maint_alerts:
            sev = alert.get("severity", "info")
            msg = alert.get("message", "")
            sty = styles["AlertCritical"] if sev == "critical" else (
                  styles["AlertWarning"]  if sev == "warning"  else styles["AlertInfo"])
            story.append(Paragraph(f"[{sev.upper()}] {msg}", sty))
        story.append(Spacer(1, 10))

    # ── CREW COMPLIANCE ──────────────────────────────────────────────────────
    crew_reports = report_data.get("crew_reports", [])
    if crew_reports:
        story.append(HRFlowable(width=W, thickness=0.5, color=MID_GRAY))
        story.append(Paragraph("Crew fatigue compliance (MLC 2006)", styles["SectionHeading"]))
        headers = ["Name", "Rank", "Work hrs/7d", "Rest hrs/7d", "Compliant"]
        rows = [
            [
                r.get("Name", ""), r.get("Rank", ""),
                str(r.get("Work hrs/7d", "")), str(r.get("Rest hrs/7d", "")),
                r.get("Compliant", ""),
            ]
            for r in crew_reports
        ]
        story.append(_data_table(headers, rows, styles))
        story.append(Spacer(1, 10))

    # ── AI INSIGHT ───────────────────────────────────────────────────────────
    ai_insight = report_data.get("ai_insight", "")
    if ai_insight:
        story.append(HRFlowable(width=W, thickness=0.5, color=MID_GRAY))
        story.append(Paragraph("AI detailed analysis (Gemini)", styles["SectionHeading"]))
        ai_box_data = [[Paragraph(ai_insight, styles["Body"])]]
        ai_box = Table(ai_box_data, colWidths=[W])
        ai_box.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, -1), LIGHT_BLUE),
            ("BOX",          (0, 0), (-1, -1), 0.5, BLUE),
            ("TOPPADDING",   (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
            ("LEFTPADDING",  (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ]))
        story.append(ai_box)
        story.append(Spacer(1, 10))

    # ── FLEET HISTORY STATS ──────────────────────────────────────────────────
    hist = report_data.get("voyage_history_stats", {})
    if hist and hist.get("total_voyages", 0) > 0:
        story.append(HRFlowable(width=W, thickness=0.5, color=MID_GRAY))
        story.append(Paragraph("Fleet historical performance", styles["SectionHeading"]))
        story.append(_metrics_row([
            ("Total voyages",  str(int(hist.get("total_voyages", 0)))),
            ("Avg delay",      f"{hist.get('avg_delay_hrs') or 0:.1f} h"),
            ("On-time rate",   f"{hist.get('on_time_pct') or 0:.1f}%"),
            ("Total fuel used",f"{hist.get('total_fuel_t') or 0:.1f} t"),
        ], styles))
        story.append(Spacer(1, 10))

    # ── FOOTER ───────────────────────────────────────────────────────────────
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width=W, thickness=0.5, color=MID_GRAY))
    story.append(Spacer(1, 4))
    story.append(Paragraph(
        "Generated by Maritime AI Dashboard  |  For operational use only  |  "
        f"Report date: {generated} UTC",
        styles["Footer"]
    ))

    doc.build(story)
    return buf.getvalue()
