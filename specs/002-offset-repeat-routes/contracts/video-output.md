# Contract: Video Output v2

**Supersedes**: [v1](../../001-trip-animation/contracts/video-output.md). The container, codec, resolution, frame rate, length, counter panel, date and final hold are unchanged. Only the way trips are drawn changes.

## Trips (changed)

- Everything in v1 still applies: the current trip is drawn at full opacity with a 3.5 px line and a head dot, and completed trips at 0.6 opacity and 2 px, with endpoint dots, in their mode colour.
- **Repeated routes**: trips between the same two places (within 10 miles), in either direction and with any mode, are stacked. The *k*-th repeat (k = 1, 2, …) is drawn `min(k, 7)` steps away from the first trip's line. One step is 0.5% of the map's height. On short routes the step shrinks so that the outermost line is at most 15% of the route's length on the map from the first. Every repeat stays on its own line.
- **Direction**: north for routes that run mostly east–west, east for routes that run mostly north–south.
- **Shape**: the line is fully offset over its middle 60% and eases smoothly back to the true endpoints, with no visible corner, where the endpoint dots stay.
- **Consistency**: the animated line and its head follow exactly the path the trip keeps in the trail.
- A trip whose route isn't shared is drawn exactly as in v1.
