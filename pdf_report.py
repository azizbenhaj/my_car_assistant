"""
Build a single PDF with listings, stats, 2025 variants, and embedded charts.
"""
from __future__ import annotations

import io
import json
import re
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _sanitize_filename_part(s: str) -> str:
    s = re.sub(r"[^\w\-]+", "_", (s or "").strip(), flags=re.UNICODE)
    return (s or "report")[:40]


def _df_to_table_data(df: pd.DataFrame, max_rows: int | None = None) -> list[list[str]]:
    if df.empty:
        return [["(no rows)"]]
    d = df.copy()
    if max_rows is not None:
        d = d.head(max_rows)
    cols = [str(c) for c in d.columns]
    d_str = d.astype(str)
    rows = [[str(v) for v in row] for row in d_str.values.tolist()]
    return [cols] + rows


def _table_flowable(table_data: list[list[str]], col_widths: list[float] | None = None):
    t = Table(table_data, repeatRows=1, colWidths=col_widths)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 7),
                ("FONTSIZE", (0, 1), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8f9fa")]),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return t


def _scatter_png(km: pd.Series, price: pd.Series) -> io.BytesIO | None:
    valid = pd.DataFrame({"km": km, "price": price}).dropna()
    if len(valid) < 1:
        return None
    fig, ax = plt.subplots(figsize=(6, 3.8))
    ax.scatter(valid["km"], valid["price"], alpha=0.65, edgecolors="none", s=28, c="#2980b9")
    ax.set_xlabel("Mileage (km)")
    ax.set_ylabel("Price")
    ax.set_title("Top 50 listings: price vs mileage")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120)
    plt.close(fig)
    buf.seek(0)
    return buf


def _line_market_png(years: pd.Series, avg_price: pd.Series) -> io.BytesIO | None:
    d = pd.DataFrame({"y": years, "p": avg_price}).dropna()
    if len(d) < 1:
        return None
    fig, ax = plt.subplots(figsize=(6, 3.8))
    ax.plot(d["y"], d["p"], marker="o", color="#27ae60", linewidth=2)
    ax.set_xlabel("Year")
    ax.set_ylabel("Average price")
    ax.set_title("Used market: average price by year (full inventory)")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=120)
    plt.close(fig)
    buf.seek(0)
    return buf


def build_results_pdf(
    *,
    extracted_car_data: dict[str, Any],
    retrieved_cars: list[dict[str, Any]],
    new_car_variants: list[dict[str, Any]],
    market_df: pd.DataFrame,
    price_min: float | None,
    price_max: float | None,
    price_avg: float | None,
    price_median: float | None,
) -> tuple[bytes, str]:
    """
    Returns (pdf_bytes, suggested_filename).
    """
    maker = extracted_car_data.get("maker") or "car"
    model = extracted_car_data.get("model") or "assistant"
    fname = f"car_report_{_sanitize_filename_part(str(maker))}_{_sanitize_filename_part(str(model))}.pdf"

    buf = io.BytesIO()
    page_size = landscape(A4)
    doc = SimpleDocTemplate(
        buf,
        pagesize=page_size,
        leftMargin=36,
        rightMargin=36,
        topMargin=42,
        bottomMargin=42,
        title="Car Assistant Report",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        name="ReportTitle",
        parent=styles["Heading1"],
        fontSize=18,
        spaceAfter=14,
        textColor=colors.HexColor("#1a1a1a"),
    )
    h2 = ParagraphStyle(
        name="H2",
        parent=styles["Heading2"],
        fontSize=12,
        spaceBefore=10,
        spaceAfter=8,
        textColor=colors.HexColor("#2c3e50"),
    )
    body = ParagraphStyle(name="Body", parent=styles["Normal"], fontSize=9, leading=12)

    story: list[Any] = []
    story.append(Paragraph("Car buy / sell assistant — full report", title_style))
    story.append(Paragraph(f"<b>Extracted query</b><br/>{json.dumps(extracted_car_data, indent=2)}", body))
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("Price statistics (top 50 similar listings)", h2))
    stats_lines = []
    if price_min is not None:
        stats_lines.append(f"Min: {price_min:,.2f}")
    if price_max is not None:
        stats_lines.append(f"Max: {price_max:,.2f}")
    if price_avg is not None:
        stats_lines.append(f"Average: {price_avg:,.2f}")
    if price_median is not None:
        stats_lines.append(f"Median: {price_median:,.2f}")
    story.append(
        Paragraph(
            "<br/>".join(stats_lines) if stats_lines else "No numeric prices in the top 50 results.",
            body,
        )
    )
    story.append(Spacer(1, 0.12 * inch))

    # Listings table (50 cars)
    story.append(Paragraph("Listings table (up to 50 cars)", h2))
    cars_df = pd.DataFrame(retrieved_cars)
    if cars_df.empty:
        story.append(Paragraph("(no listings)", body))
    else:
        ncols = len(cars_df.columns)
        usable = page_size[0] - 72
        cw = [usable / max(ncols, 1)] * ncols
        story.append(_table_flowable(_df_to_table_data(cars_df, max_rows=50), col_widths=cw))
    story.append(Spacer(1, 0.15 * inch))

    # Scatter plot
    if not cars_df.empty and "km" in cars_df.columns and "price" in cars_df.columns:
        scatter_buf = _scatter_png(
            pd.to_numeric(cars_df["km"], errors="coerce"),
            pd.to_numeric(cars_df["price"], errors="coerce"),
        )
        if scatter_buf:
            story.append(Paragraph("Chart: price vs mileage (top 50)", h2))
            story.append(Image(ImageReader(scatter_buf), width=6.8 * inch, height=3.2 * inch))
            story.append(Spacer(1, 0.12 * inch))

    story.append(PageBreak())
    story.append(Paragraph("2025 new-car variants (characteristics)", h2))
    var_df = pd.DataFrame(new_car_variants)
    if var_df.empty:
        story.append(Paragraph("(no 2025 variant rows for this maker/model)", body))
    else:
        ncols = len(var_df.columns)
        usable = page_size[0] - 72
        cw = [usable / max(ncols, 1)] * ncols
        story.append(_table_flowable(_df_to_table_data(var_df), col_widths=cw))
    story.append(Spacer(1, 0.15 * inch))

    story.append(Paragraph("Used market: average price by year (full inventory)", h2))
    if market_df.empty:
        story.append(Paragraph("(no market rows for this maker/model)", body))
    else:
        mdf = market_df.copy()
        mdf["avg_price"] = mdf["avg_price"].round(2)
        m_show = mdf.rename(columns={"year": "Year", "avg_price": "Avg price", "listings": "Listings"})
        ncols = len(m_show.columns)
        usable = page_size[0] - 72
        cw = [usable / max(ncols, 1)] * ncols
        story.append(_table_flowable(_df_to_table_data(m_show), col_widths=cw))
        line_buf = _line_market_png(mdf["year"], mdf["avg_price"])
        if line_buf:
            story.append(Spacer(1, 0.1 * inch))
            story.append(Image(ImageReader(line_buf), width=6.8 * inch, height=3.2 * inch))

    doc.build(story)
    pdf_bytes = buf.getvalue()
    buf.close()
    return pdf_bytes, fname
