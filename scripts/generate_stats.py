"""Render GitHub release download and star statistics as themed SVG charts.

The ``stats`` GitHub Actions workflow fetches the raw releases and stargazers
JSON with ``gh api`` and invokes this script. It appends a daily download
snapshot, recomputes the full cumulative star timeline, and renders light and
dark SVG charts into the ``stats`` branch worktree.

Pure standard library on purpose: the workflow needs no third-party dependency
and this script never touches the network (the raw JSON is fetched by ``gh``),
so it can also be exercised against fixture files.

GitHub sanitises inline SVG (it strips scripts and may drop ``<style>`` blocks),
so every chart is a self-contained document that carries its colours as
presentation attributes and ships one file per theme, swapped in the README via
``<picture>`` + ``prefers-color-scheme``.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping

# Series identifiers (kept out of literal comparisons for clarity).
DOWNLOADS_SERIES = "downloads"
STARS_SERIES = "stars"

# Everything stays in the system UI sans per the dataviz skill. Quote the one
# family that contains a space with single quotes so the value is valid inside a
# double-quoted SVG attribute.
FONT_FAMILY = "system-ui, -apple-system, 'Segoe UI', sans-serif"

# Theme palette validated with the dataviz skill's validate_palette.js against
# the light surface #fcfcfb and the dark surface #1a1a19: downloads use
# categorical slot 1 (blue), stars use slot 2 (orange); chrome/ink roles are the
# reference palette's chart-chrome values for each surface.


@dataclass(frozen=True)
class Theme:
    """Colour roles for one render mode (light or dark)."""

    name: str
    surface: str
    ink: str
    secondary: str
    grid: str
    baseline: str
    downloads: str
    stars: str


LIGHT_THEME = Theme(
    name="light",
    surface="#fcfcfb",
    ink="#0b0b0b",
    secondary="#52514e",
    grid="#e1e0d9",
    baseline="#c3c2b7",
    downloads="#2a78d6",
    stars="#eb6834",
)
DARK_THEME = Theme(
    name="dark",
    surface="#1a1a19",
    ink="#ffffff",
    secondary="#c3c2b7",
    grid="#2c2c2a",
    baseline="#383835",
    downloads="#3987e5",
    stars="#d95926",
)

# Shared typography and axis layout.
TITLE_X = 28
TITLE_Y = 34
SUBTITLE_Y = 54
TITLE_FONT_SIZE = 19
SUBTITLE_FONT_SIZE = 13
AXIS_FONT_SIZE = 12
LABEL_FONT_SIZE = 12
AXIS_LABEL_DY = 20
LABEL_BASELINE_DY = 4
Y_TICK_COUNT = 5
MAX_X_TICKS = 6
NICE_FACTORS = (1, 2, 2.5, 5, 10)

# Line charts (downloads-over-time, stars-over-time).
LINE_WIDTH = 960
LINE_HEIGHT = 420
LINE_MARGIN_TOP = 78
LINE_MARGIN_RIGHT = 60
LINE_MARGIN_BOTTOM = 48
LINE_MARGIN_LEFT = 76
LINE_STROKE = 2
MARKER_RADIUS = 4.5
MARKER_LABEL_DX = 8
MARKER_LABEL_DY = 10

# Horizontal bar chart (downloads per release version).
BAR_WIDTH = 960
BAR_ROW_HEIGHT = 22
BAR_THICKNESS = 13
BAR_MARGIN_TOP = 78
BAR_MARGIN_BOTTOM = 44
BAR_MARGIN_LEFT = 108
BAR_MARGIN_RIGHT = 96
BAR_CORNER = 3
BAR_LABEL_GAP = 6
TAG_LABEL_GAP = 8
Y_LABEL_GAP = 10

ISO_DATE_LENGTH = 10
MONTH_LENGTH = 7


@dataclass(frozen=True)
class VersionDownloads:
    """Total download count for one release tag."""

    tag: str
    downloads: int
    published_at: str


@dataclass(frozen=True)
class TimePoint:
    """A single dated value in a time series (date as ``YYYY-MM-DD``)."""

    date: str
    value: int


@dataclass(frozen=True)
class PlotBox:
    """Pixel rectangle that holds the plotted marks, excluding margins."""

    left: float
    top: float
    width: float
    height: float


@dataclass(frozen=True)
class TimeScale:
    """Mapping from dated values to pixels for a time-series line chart."""

    box: PlotBox
    min_ordinal: int
    span: int
    ticks: tuple[int, ...]
    top_value: int


@dataclass(frozen=True)
class LineChart:
    """A single-series time-series line chart."""

    title: str
    subtitle: str
    points: list[TimePoint]
    series: str


@dataclass(frozen=True)
class BarChart:
    """A horizontal bar chart of per-version download totals."""

    title: str
    subtitle: str
    bars: list[VersionDownloads]


def _downloads_by_version(path: Path) -> list[VersionDownloads]:
    """Read releases JSON and total each tag's release-asset downloads.

    A pre-release with no uploaded asset contributes zero.

    Returns:
        Version totals ordered newest release first.

    """
    releases = json.loads(path.read_text(encoding="utf-8"))
    versions: list[VersionDownloads] = []
    for release in releases:
        assets = release.get("assets") or []
        downloads = sum(int(asset.get("download_count", 0)) for asset in assets)
        versions.append(
            VersionDownloads(
                tag=str(release.get("tag_name", "")),
                downloads=downloads,
                published_at=str(release.get("published_at") or ""),
            ),
        )
    versions.sort(key=lambda version: version.published_at, reverse=True)
    return versions


def _total_downloads(versions: list[VersionDownloads]) -> int:
    """Sum the download counts across all release versions.

    Returns:
        The repository-wide cumulative download total.

    """
    return sum(version.downloads for version in versions)


def _update_downloads_history(
    path: Path,
    snapshot_date: str,
    total: int,
    versions: list[VersionDownloads],
) -> list[TimePoint]:
    """Upsert today's download snapshot and return the total-over-time series.

    GitHub reports only the current cumulative ``download_count``, with no
    history, so the total-over-time curve is accumulated forward one daily
    snapshot at a time. A snapshot for ``snapshot_date`` replaces any existing
    row with the same date, keeping a same-day re-run idempotent.

    Returns:
        The accumulated total-download series ordered by date.

    """
    history: list[dict[str, Any]] = []
    if path.exists():
        loaded = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            history = [row for row in loaded if row.get("date") != snapshot_date]
    row: dict[str, Any] = {
        "date": snapshot_date,
        "total": total,
        "by_version": {version.tag: version.downloads for version in versions},
    }
    history.append(row)
    history.sort(key=lambda item: str(item["date"]))
    path.write_text(
        json.dumps(history, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return [
        TimePoint(date=str(item["date"]), value=int(item["total"])) for item in history
    ]


def _star_timeline(path: Path) -> list[TimePoint]:
    """Read stargazers JSON and build the cumulative star count per day.

    Stars carry a ``starred_at`` timestamp, so the full history back to the
    first star is recomputed on every run (self-healing, order-independent).

    Returns:
        One point per day that gained stars, with the running total.

    """
    stargazers = json.loads(path.read_text(encoding="utf-8"))
    per_day: dict[str, int] = {}
    for entry in stargazers:
        day = str(entry["starred_at"])[:ISO_DATE_LENGTH]
        per_day[day] = per_day.get(day, 0) + 1
    timeline: list[TimePoint] = []
    running = 0
    for day in sorted(per_day):
        running += per_day[day]
        timeline.append(TimePoint(date=day, value=running))
    return timeline


def _write_stars(path: Path, timeline: list[TimePoint]) -> None:
    """Write the cumulative star timeline to ``path`` as JSON."""
    rows = [{"date": point.date, "count": point.value} for point in timeline]
    path.write_text(
        json.dumps(rows, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _escape(text: str) -> str:
    """Escape XML-special characters in SVG text content.

    Returns:
        The text with ``&``, ``<`` and ``>`` replaced by entities.

    """
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _format_count(value: int) -> str:
    """Format an integer with thousands separators.

    Returns:
        The grouped decimal string, e.g. ``58,097``.

    """
    return f"{value:,}"


def _attr(value: object) -> str:
    """Serialise one SVG attribute value, rounding floats to one decimal.

    Returns:
        The attribute value as a string.

    """
    if isinstance(value, float):
        return f"{value:.1f}"
    return str(value)


def _tag(name: str, attrs: Mapping[str, object], text: str | None = None) -> str:
    """Build one SVG element from attributes and optional (escaped) text.

    Returns:
        The serialised SVG element.

    """
    body = " ".join(f'{key}="{_attr(value)}"' for key, value in attrs.items())
    if text is None:
        return f"<{name} {body}/>"
    return f"<{name} {body}>{_escape(text)}</{name}>"


def _nice_ticks(max_value: int, count: int = Y_TICK_COUNT) -> list[int]:
    """Compute rounded axis ticks from zero up to a nice bound >= max_value.

    Returns:
        Ascending tick values including zero and the upper bound.

    """
    if not max_value:
        return [0]
    raw_step = max_value / count
    magnitude = 10.0 ** math.floor(math.log10(raw_step))
    step = magnitude
    for factor in NICE_FACTORS:
        step = factor * magnitude
        if step >= raw_step:
            break
    top = math.ceil(max_value / step) * step
    ticks: list[int] = []
    value = 0.0
    while value <= top + step / 2:
        ticks.append(round(value))
        value += step
    return ticks


def _even_indices(length: int, count: int) -> list[int]:
    """Pick up to ``count`` evenly spaced indices across a sequence length.

    Returns:
        Sorted, de-duplicated indices into a sequence of the given length.

    """
    if length <= count:
        return list(range(length))
    step = (length - 1) / (count - 1)
    return sorted({round(i * step) for i in range(count)})


def _series_color(theme: Theme, series: str) -> str:
    """Resolve the accent colour for a named series in the given theme.

    Returns:
        The hex colour for the series on this theme's surface.

    """
    if series == STARS_SERIES:
        return theme.stars
    return theme.downloads


def _svg_document(width: int, height: int, theme: Theme, body: list[str]) -> str:
    """Wrap SVG body fragments in a themed, self-contained SVG document.

    Returns:
        The complete SVG markup, newline-terminated.

    """
    root: dict[str, object] = {
        "xmlns": "http://www.w3.org/2000/svg",
        "width": width,
        "height": height,
        "viewBox": f"0 0 {width} {height}",
        "font-family": FONT_FAMILY,
    }
    opening = " ".join(f'{key}="{_attr(value)}"' for key, value in root.items())
    background = _tag("rect", {"width": width, "height": height, "fill": theme.surface})
    return "\n".join([f"<svg {opening}>", background, *body, "</svg>"]) + "\n"


def _heading(theme: Theme, title: str, subtitle: str) -> list[str]:
    """Build the title and optional subtitle text elements.

    Returns:
        SVG text fragments for the chart heading.

    """
    parts = [
        _tag(
            "text",
            {
                "x": TITLE_X,
                "y": TITLE_Y,
                "fill": theme.ink,
                "font-size": TITLE_FONT_SIZE,
                "font-weight": 600,
            },
            title,
        ),
    ]
    if subtitle:
        parts.append(
            _tag(
                "text",
                {
                    "x": TITLE_X,
                    "y": SUBTITLE_Y,
                    "fill": theme.secondary,
                    "font-size": SUBTITLE_FONT_SIZE,
                },
                subtitle,
            ),
        )
    return parts


def _empty_note(theme: Theme, box: PlotBox) -> str:
    """Build a centred placeholder shown when a chart has no data.

    Returns:
        A single SVG text fragment.

    """
    return _tag(
        "text",
        {
            "x": box.left + box.width / 2,
            "y": box.top + box.height / 2,
            "fill": theme.secondary,
            "font-size": AXIS_FONT_SIZE,
            "text-anchor": "middle",
        },
        "No data yet",
    )


def _baseline(box: PlotBox, theme: Theme) -> str:
    """Build the horizontal x-axis baseline.

    Returns:
        A single SVG line fragment.

    """
    y = box.top + box.height
    return _tag(
        "line",
        {
            "x1": box.left,
            "y1": y,
            "x2": box.left + box.width,
            "y2": y,
            "stroke": theme.baseline,
            "stroke-width": 1,
        },
    )


def _scale_point(scale: TimeScale, point: TimePoint) -> tuple[float, float]:
    """Map a dated value to pixel coordinates inside the plot box.

    Returns:
        The ``(x, y)`` pixel position of the point.

    """
    ordinal = date.fromisoformat(point.date).toordinal()
    # A zero-span series (a single snapshot, e.g. day one) sits at the
    # horizontal centre so its value label clears the left y-axis labels.
    ratio = (ordinal - scale.min_ordinal) / scale.span if scale.span else 0.5
    x = scale.box.left + scale.box.width * ratio
    y = scale.box.top + scale.box.height * (1 - point.value / scale.top_value)
    return x, y


def _polyline_points(scale: TimeScale, points: list[TimePoint]) -> str:
    """Build the ``points`` attribute string for the series polyline.

    Returns:
        Space-separated ``x,y`` pixel pairs.

    """
    pairs = (_scale_point(scale, point) for point in points)
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pairs)


def _line_gridlines(scale: TimeScale, theme: Theme) -> list[str]:
    """Build horizontal gridlines and right-aligned y-axis tick labels.

    Returns:
        SVG line and text fragments for the y axis.

    """
    marks: list[str] = []
    box = scale.box
    for tick in scale.ticks:
        y = box.top + box.height * (1 - tick / scale.top_value)
        marks.extend(
            [
                _tag(
                    "line",
                    {
                        "x1": box.left,
                        "y1": y,
                        "x2": box.left + box.width,
                        "y2": y,
                        "stroke": theme.grid,
                        "stroke-width": 1,
                    },
                ),
                _tag(
                    "text",
                    {
                        "x": box.left - Y_LABEL_GAP,
                        "y": y + LABEL_BASELINE_DY,
                        "fill": theme.secondary,
                        "font-size": AXIS_FONT_SIZE,
                        "text-anchor": "end",
                    },
                    _format_count(tick),
                ),
            ],
        )
    return marks


def _line_x_labels(
    scale: TimeScale,
    theme: Theme,
    points: list[TimePoint],
) -> list[str]:
    """Build evenly spaced month (``YYYY-MM``) labels along the x axis.

    Returns:
        SVG text fragments for the x axis.

    """
    labels: list[str] = []
    baseline_y = scale.box.top + scale.box.height
    for index in _even_indices(len(points), MAX_X_TICKS):
        point = points[index]
        x, _ = _scale_point(scale, point)
        labels.append(
            _tag(
                "text",
                {
                    "x": x,
                    "y": baseline_y + AXIS_LABEL_DY,
                    "fill": theme.secondary,
                    "font-size": AXIS_FONT_SIZE,
                    "text-anchor": "middle",
                },
                point.date[:MONTH_LENGTH],
            ),
        )
    return labels


def _line_end_marker(
    scale: TimeScale,
    theme: Theme,
    point: TimePoint,
    color: str,
) -> list[str]:
    """Build the marker and direct value label for the latest point.

    Returns:
        SVG circle and text fragments for the series head.

    """
    x, y = _scale_point(scale, point)
    return [
        _tag(
            "circle",
            {"cx": x, "cy": y, "r": MARKER_RADIUS, "fill": color},
        ),
        _tag(
            "text",
            {
                "x": x - MARKER_LABEL_DX,
                "y": y - MARKER_LABEL_DY,
                "fill": theme.ink,
                "font-size": LABEL_FONT_SIZE,
                "font-weight": 600,
                "text-anchor": "end",
            },
            _format_count(point.value),
        ),
    ]


def _render_line(chart: LineChart, theme: Theme) -> str:
    """Render a single-series time-series line chart as a themed SVG.

    Returns:
        The complete SVG markup for the chart.

    """
    box = PlotBox(
        left=LINE_MARGIN_LEFT,
        top=LINE_MARGIN_TOP,
        width=LINE_WIDTH - LINE_MARGIN_LEFT - LINE_MARGIN_RIGHT,
        height=LINE_HEIGHT - LINE_MARGIN_TOP - LINE_MARGIN_BOTTOM,
    )
    body = _heading(theme, chart.title, chart.subtitle)
    if not chart.points:
        body.append(_empty_note(theme, box))
        return _svg_document(LINE_WIDTH, LINE_HEIGHT, theme, body)
    ordinals = [date.fromisoformat(point.date).toordinal() for point in chart.points]
    min_ordinal = min(ordinals)
    ticks = tuple(_nice_ticks(max(point.value for point in chart.points)))
    scale = TimeScale(
        box=box,
        min_ordinal=min_ordinal,
        span=max(ordinals) - min_ordinal,
        ticks=ticks,
        top_value=ticks[-1] or 1,
    )
    color = _series_color(theme, chart.series)
    body.extend(_line_gridlines(scale, theme))
    body.extend(
        [
            _baseline(box, theme),
            _tag(
                "polyline",
                {
                    "fill": "none",
                    "stroke": color,
                    "stroke-width": LINE_STROKE,
                    "stroke-linejoin": "round",
                    "stroke-linecap": "round",
                    "points": _polyline_points(scale, chart.points),
                },
            ),
        ],
    )
    body.extend(_line_x_labels(scale, theme, chart.points))
    body.extend(_line_end_marker(scale, theme, chart.points[-1], color))
    return _svg_document(LINE_WIDTH, LINE_HEIGHT, theme, body)


def _bar_axis(
    box: PlotBox,
    theme: Theme,
    ticks: list[int],
    top_value: int,
) -> list[str]:
    """Build vertical gridlines and bottom value labels for the bar chart.

    Returns:
        SVG line and text fragments for the value axis.

    """
    marks: list[str] = []
    baseline_y = box.top + box.height
    for tick in ticks:
        x = box.left + box.width * (tick / top_value)
        marks.extend(
            [
                _tag(
                    "line",
                    {
                        "x1": x,
                        "y1": box.top,
                        "x2": x,
                        "y2": baseline_y,
                        "stroke": theme.grid,
                        "stroke-width": 1,
                    },
                ),
                _tag(
                    "text",
                    {
                        "x": x,
                        "y": baseline_y + AXIS_LABEL_DY,
                        "fill": theme.secondary,
                        "font-size": AXIS_FONT_SIZE,
                        "text-anchor": "middle",
                    },
                    _format_count(tick),
                ),
            ],
        )
    return marks


def _bar_rows(
    box: PlotBox,
    theme: Theme,
    bars: list[VersionDownloads],
    top_value: int,
) -> list[str]:
    """Build one labelled horizontal bar per release version.

    Returns:
        SVG text and rect fragments, newest release at the top.

    """
    rows: list[str] = []
    for index, bar in enumerate(bars):
        center_y = box.top + index * BAR_ROW_HEIGHT + BAR_ROW_HEIGHT / 2
        width = box.width * (bar.downloads / top_value)
        rows.append(
            _tag(
                "text",
                {
                    "x": box.left - TAG_LABEL_GAP,
                    "y": center_y + LABEL_BASELINE_DY,
                    "fill": theme.secondary,
                    "font-size": LABEL_FONT_SIZE,
                    "text-anchor": "end",
                },
                bar.tag,
            ),
        )
        if width:
            rows.append(
                _tag(
                    "rect",
                    {
                        "x": box.left,
                        "y": center_y - BAR_THICKNESS / 2,
                        "width": width,
                        "height": BAR_THICKNESS,
                        "rx": BAR_CORNER,
                        "fill": theme.downloads,
                    },
                ),
            )
        rows.append(
            _tag(
                "text",
                {
                    "x": box.left + width + BAR_LABEL_GAP,
                    "y": center_y + LABEL_BASELINE_DY,
                    "fill": theme.ink,
                    "font-size": LABEL_FONT_SIZE,
                    "text-anchor": "start",
                },
                _format_count(bar.downloads),
            ),
        )
    return rows


def _render_bars(chart: BarChart, theme: Theme) -> str:
    """Render a horizontal per-version downloads bar chart as a themed SVG.

    Returns:
        The complete SVG markup for the chart.

    """
    height = BAR_MARGIN_TOP + len(chart.bars) * BAR_ROW_HEIGHT + BAR_MARGIN_BOTTOM
    box = PlotBox(
        left=BAR_MARGIN_LEFT,
        top=BAR_MARGIN_TOP,
        width=BAR_WIDTH - BAR_MARGIN_LEFT - BAR_MARGIN_RIGHT,
        height=len(chart.bars) * BAR_ROW_HEIGHT,
    )
    body = _heading(theme, chart.title, chart.subtitle)
    if not chart.bars:
        body.append(_empty_note(theme, box))
        return _svg_document(BAR_WIDTH, height, theme, body)
    ticks = _nice_ticks(max(bar.downloads for bar in chart.bars))
    top_value = ticks[-1] or 1
    body.extend(_bar_axis(box, theme, ticks, top_value))
    body.extend(_bar_rows(box, theme, chart.bars, top_value))
    return _svg_document(BAR_WIDTH, height, theme, body)


def _line_subtitle(points: list[TimePoint]) -> str:
    """Build a subtitle naming the latest value and date.

    Returns:
        A subtitle like ``58,097 on 2026-12-02``, or empty when no points.

    """
    if not points:
        return ""
    latest = points[-1]
    return f"{_format_count(latest.value)} on {latest.date}"


def _render_all(
    charts_dir: Path,
    versions: list[VersionDownloads],
    total: int,
    download_series: list[TimePoint],
    stars: list[TimePoint],
) -> None:
    """Render and write all six light/dark SVG charts into ``charts_dir``."""
    by_version = BarChart(
        title="GitHub release downloads by version",
        subtitle=f"{_format_count(total)} downloads across {len(versions)} releases",
        bars=versions,
    )
    downloads_line = LineChart(
        title="Total GitHub release downloads over time",
        subtitle=_line_subtitle(download_series),
        points=download_series,
        series=DOWNLOADS_SERIES,
    )
    stars_line = LineChart(
        title="GitHub stars over time",
        subtitle=_line_subtitle(stars),
        points=stars,
        series=STARS_SERIES,
    )
    for theme in (LIGHT_THEME, DARK_THEME):
        renders = {
            f"downloads-by-version-{theme.name}.svg": _render_bars(by_version, theme),
            f"downloads-total-{theme.name}.svg": _render_line(downloads_line, theme),
            f"stars-{theme.name}.svg": _render_line(stars_line, theme),
        }
        for filename, markup in renders.items():
            (charts_dir / filename).write_text(markup, encoding="utf-8")


def _parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns:
        The parsed argument namespace.

    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--releases",
        type=Path,
        required=True,
        help="raw releases JSON path",
    )
    parser.add_argument(
        "--stargazers",
        type=Path,
        required=True,
        help="raw stargazers JSON path",
    )
    parser.add_argument(
        "--work-dir",
        type=Path,
        required=True,
        help="stats-branch worktree holding data/ and charts/",
    )
    parser.add_argument(
        "--snapshot-date",
        default=datetime.now(tz=UTC).date().isoformat(),
        help="ISO date for today's download snapshot (default: today UTC)",
    )
    return parser.parse_args()


def main() -> None:
    """Accumulate the daily snapshot, rebuild star history, and render charts."""
    args = _parse_args()
    work_dir: Path = args.work_dir
    data_dir = work_dir / "data"
    charts_dir = work_dir / "charts"
    data_dir.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)

    versions = _downloads_by_version(args.releases)
    total = _total_downloads(versions)
    download_series = _update_downloads_history(
        data_dir / "downloads_history.json",
        args.snapshot_date,
        total,
        versions,
    )
    stars = _star_timeline(args.stargazers)
    _write_stars(data_dir / "stars.json", stars)
    _render_all(charts_dir, versions, total, download_series, stars)


if __name__ == "__main__":
    main()
