"""One real end-to-end render (no network beyond the cached basemap)."""

import re
import subprocess
from datetime import date

import imageio_ffmpeg
import matplotlib
from pyproj import Geod

from trip_animator.places import Place
from trip_animator.render import render_video
from trip_animator.trips import TransitMode, Trip, summarize


def make_trip(n, mode, a, b, miles):
    pa = Place(f"a{n}", a[1], a[0], f"a{n}", "coords")
    pb = Place(f"b{n}", b[1], b[0], f"b{n}", "coords")
    mid = Geod(ellps="WGS84").npts(a[0], a[1], b[0], b[1], 62)
    return Trip(n, date(2010 + n, 1, 1), mode, pa, pb, miles, ((pa.lon, pa.lat), *mid, (pb.lon, pb.lat)))


def test_render_short_video(tmp_path):
    trips = [
        make_trip(1, TransitMode.PLANE, (-71.0, 42.4), (-122.4, 37.6), 2704),
        make_trip(2, TransitMode.CAR, (-71.0, 42.4), (-70.3, 43.7), 98),
        make_trip(3, TransitMode.TRAIN, (2.35, 48.86), (4.84, 45.76), 290),
        make_trip(4, TransitMode.PLANE, (-118.4, 33.9), (140.4, 35.8), 5451),
        make_trip(5, TransitMode.BOAT, (1.31, 51.13), (1.86, 50.95), 26),
    ]
    out = tmp_path / "trips.mp4"
    rc_before, backend_before = dict(matplotlib.rcParams), matplotlib.get_backend()

    render_video(trips, summarize(trips), out, duration_s=5)

    assert out.exists()
    frames, secs = imageio_ffmpeg.count_frames_and_secs(str(out))
    assert abs(frames - 240) <= 1
    assert abs(secs - 8) < 0.1

    probe = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(out)],
                           capture_output=True, text=True).stderr
    video = next(l for l in probe.splitlines() if "Video:" in l)
    assert "h264" in video and "yuv420p" in video
    assert re.search(r"\b1920x1080\b", video)

    assert dict(matplotlib.rcParams) == rc_before
    assert matplotlib.get_backend() == backend_before


def test_render_repeated_route(tmp_path):
    a, b = (-71.0, 42.4), (-122.4, 37.6)
    trips = [
        make_trip(1, TransitMode.PLANE, a, b, 2704),
        make_trip(2, TransitMode.PLANE, b, a, 2704),
        make_trip(3, TransitMode.CAR, a, b, 2704),
        make_trip(4, TransitMode.TRAIN, (2.35, 48.86), (4.84, 45.76), 290),
    ]
    out = tmp_path / "repeats.mp4"

    render_video(trips, summarize(trips), out, duration_s=3)

    frames, _ = imageio_ffmpeg.count_frames_and_secs(str(out))
    assert abs(frames - 180) <= 1
    probe = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(out)],
                           capture_output=True, text=True).stderr
    assert re.search(r"\b1920x1080\b", probe)
