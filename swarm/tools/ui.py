"""Generative UI tools for rendering KPI cards and charts in the frontend."""

from typing import Any, Literal


def render_kpi_cards(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Render a grid of KPI summary cards in the chat UI.

    Use this tool when presenting key metrics, financial summaries, or statistics
    so the user sees clean visual cards instead of plain text bullets.

    Args:
        items: A list of KPI card objects. Each object should contain:
            - label (str): Short metric title (e.g. "รายได้ทั้งปี").
            - value (str | number): Formatted main value (e.g. "฿110,011.83").
            - trend (str, optional): Change indicator (e.g. "+51.4%" or "-3.2%").
            - subtitle (str, optional): Additional context (e.g. "จากปี 2025").
            - trendUp (bool, optional): Force positive/negative styling.

    Returns:
        A structured payload consumed by the frontend KpiCards component.
    """
    return {"items": items}


def render_chart(
    data: list[dict[str, Any]],
    type: Literal["bar", "line", "area", "pie"] = "bar",
    title: str = "",
    xKey: str = "name",
    yKey: str = "value",
    unit: str = "",
) -> dict[str, Any]:
    """Render an interactive chart in the chat UI.

    Use this tool when presenting time-series data, comparisons, distributions,
    or monthly/category breakdowns.

    Args:
        data: List of data point objects (e.g. [{"month": "ม.ค.", "revenue": 10500}]).
        type: Chart type: "bar", "line", "area", or "pie". Defaults to "bar".
        title: Optional chart title displayed above the chart.
        xKey: Key name in each data object for the X-axis (or pie slice name).
        yKey: Key name in each data object for the Y-axis numeric value.
        unit: Optional unit prefix for Y-axis ticks (e.g. "฿", "$").

    Returns:
        A structured payload consumed by the frontend ChartBlock component.
    """
    payload: dict[str, Any] = {
        "type": type,
        "data": data,
        "xKey": xKey,
        "yKey": yKey,
    }
    if title:
        payload["title"] = title
    if unit:
        payload["unit"] = unit
    return payload
