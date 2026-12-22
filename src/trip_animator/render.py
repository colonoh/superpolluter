"""Draw the trips onto a map and encode the frames as an MP4.

Contract: specs/002-offset-repeat-routes/contracts/video-output.md (v2).

No process-wide matplotlib state is touched (Constitution §4): the figure is built without
pyplot and the ffmpeg path is set only inside an rc_context for the duration of the render.
"""

import math
from collections.abc import Callable
from pathlib import Path

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import imageio_ffmpeg
import matplotlib
from matplotlib.animation import FFMpegWriter
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection
from matplotlib.patches import FancyBboxPatch
from matplotlib.figure import Figure

from trip_animator.timeline import (OFFSET_STEP_FRAC, Timeline, central_longitude, counter_values, fit_extent,
                                    offset_xy, split_antimeridian, to_map_xy)
from trip_animator.trips import MileageSummary, TransitMode, Trip, route_repeats

WIDTH_IN, HEIGHT_IN, DPI = 19.2, 10.8, 100
TRAIL_ALPHA, TRAIL_WIDTH, CURRENT_WIDTH = 0.6, 2.0, 3.5
PANEL_FONT = {"family": "monospace", "size": 20}
PANEL_BOX = {"facecolor": "white", "alpha": 0.85, "edgecolor": "#999999", "boxstyle": "round,pad=0.5"}


def render_video(
    trips: list[Trip],
    summary: MileageSummary,
    out_path: Path | str,
    duration_s: float,
    fps: int = 30,
    hold_s: float = 3,
    progress: Callable[[int, int], None] | None = None,
) -> None:
    timeline = Timeline(len(trips), duration_s, fps, hold_s)
    central = central_longitude(trips)
    extent = fit_extent(trips, central)
    step = OFFSET_STEP_FRAC * (extent[3] - extent[2])
    offset = [offset_xy(to_map_xy(t.path, central), r, step) for t, r in zip(trips, route_repeats(trips))]
    segments = [split_antimeridian(xy) for xy in offset]

    fig = Figure(figsize=(WIDTH_IN, HEIGHT_IN), dpi=DPI)
    FigureCanvasAgg(fig)
    proj = ccrs.PlateCarree(central_longitude=central)
    ax = fig.add_axes((0, 0, 1, 1), projection=proj)
    ax.set_extent(extent, crs=proj)
    ax.add_feature(cfeature.OCEAN, facecolor="white")
    ax.add_feature(cfeature.LAND, facecolor="#e3e3e3")
    ax.add_feature(cfeature.COASTLINE, linewidth=0.5, edgecolor="#777777")
    ax.add_feature(cfeature.BORDERS, linewidth=0.4, edgecolor="#999999")

    trails = {m: LineCollection([], colors=m.colour, linewidths=TRAIL_WIDTH, alpha=TRAIL_ALPHA) for m in TransitMode}
    for collection in trails.values():
        ax.add_collection(collection)
    # Endpoint dots keep short trips visible at world scale.
    ends = {m: ax.plot([], [], "o", color=m.colour, alpha=TRAIL_ALPHA, markersize=4, zorder=4)[0] for m in TransitMode}
    current = LineCollection([], linewidths=CURRENT_WIDTH)
    ax.add_collection(current)
    (head,) = ax.plot([], [], "o", markersize=8, zorder=5)
    counters = _counter_panel(fig)
    date_text = fig.text(0.985, 0.955, "", ha="right", va="top", fontsize=40, fontweight="bold", bbox=PANEL_BOX)

    drawn: dict[TransitMode, list] = {m: [] for m in TransitMode}
    dots: dict[TransitMode, list] = {m: [] for m in TransitMode}
    completed = 0  # trips already moved into the trails
    writer = FFMpegWriter(fps=fps, codec="libx264",
                          extra_args=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    with matplotlib.rc_context({"animation.ffmpeg_path": imageio_ffmpeg.get_ffmpeg_exe()}):
        with writer.saving(fig, str(out_path), dpi=DPI):
            for i in range(timeline.total_frames):
                index, share = timeline.frame(i)
                holding = i >= timeline.anim_frames
                while completed < (len(trips) if holding else index):
                    mode = trips[completed].mode
                    drawn[mode].extend(segments[completed])
                    dots[mode] += [segments[completed][0][0], segments[completed][-1][-1]]
                    trails[mode].set_segments(drawn[mode])
                    ends[mode].set_data([p[0] for p in dots[mode]], [p[1] for p in dots[mode]])
                    completed += 1
                trip = trips[index]
                partial = [] if holding else _visible_part(offset[index], share)
                current.set_segments(partial)
                current.set_color(trip.mode.colour)
                head.set_data([partial[-1][-1][0]] if partial else [], [partial[-1][-1][1]] if partial else [])
                head.set_color(trip.mode.colour)
                values = {m: summary.by_mode[m][1] for m in TransitMode} if holding else \
                    counter_values(trips, index, share)
                _update_counters(counters, values, summary.total[1] if holding else sum(values.values()))
                date_text.set_text(trip.date.isoformat())
                writer.grab_frame()
                if progress:
                    progress(i + 1, timeline.total_frames)


def _visible_part(xy: list, share: float) -> list:
    """The drawn-so-far part of a trip's (offset) map path, so it matches the trail exactly."""
    return split_antimeridian(xy[:max(2, math.ceil(share * len(xy)))])


def _counter_panel(fig: Figure) -> dict:
    """One row per mode (coloured swatch + name + miles) and a total row; doubles as the legend."""
    rows = {}
    top, step = 0.955, 0.05
    labels = [*TransitMode, "total"]
    fig.patches.append(FancyBboxPatch(
        (0.012, top - step * len(labels) - 0.012), 0.33, step * len(labels) + 0.02,
        transform=fig.transFigure, **{k: v for k, v in PANEL_BOX.items() if k != "boxstyle"},
        boxstyle="round,pad=0.005"))
    for n, key in enumerate(labels):
        y = top - n * step
        if key != "total":
            fig.text(0.02, y, "■", color=key.colour, fontsize=26, va="top")
        rows[key] = fig.text(0.045, y, "", va="top", fontdict=PANEL_FONT,
                             fontweight="bold" if key == "total" else "normal")
    return rows


def _update_counters(rows: dict, values: dict, total: float) -> None:
    for mode, miles in values.items():
        rows[mode].set_text(f"{mode.label:<6}{miles:>12,.0f} mi")
    rows["total"].set_text(f"{'total':<6}{total:>12,.0f} mi")
