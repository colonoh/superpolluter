# Contract: Video Output

> **Superseded** by [specs/002-offset-repeat-routes/contracts/video-output.md](../../002-offset-repeat-routes/contracts/video-output.md). Kept unchanged below as history.

**Version**: 1. Any change to the container, codec, resolution, frame rate or frame layout bumps this version.

| Property | Value |
|----------|-------|
| Container | MP4, with `+faststart` (moov atom at the front) |
| Video codec | H.264 (libx264), pixel format `yuv420p` |
| Resolution | 1920×1080 |
| Frame rate | 30 fps |
| Audio | none |
| Length | `duration` + 3 s hold, ±1 frame |

## Frame layout

- **Map**: fills the whole frame. Its extent is auto-fit to all trip points (research R5).
- **Top left**: a counter panel with one row per mode (plane, train, boat, car). Each row has a colour swatch, the mode name and a running mile count. The panel also has a `total` row, and doubles as the legend.
- **Top right**: the current trip's date, as `YYYY-MM-DD`.
- **Trips**: the trip being drawn uses full opacity, a 3.5 px line and a dot at its leading point. Completed trips use 0.6 opacity and a 2 px line, with small dots at both endpoints so short trips stay visible, in their mode colour. During the final hold every trip is drawn as completed.
- **Final hold**: all trips are visible and the counters show the totals from `MileageSummary`, identical to the printed summary.
