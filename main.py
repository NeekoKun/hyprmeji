#!/usr/bin/env python3

import argparse
import os
import subprocess
import sys
import time
from dataclasses import dataclass

from pywayland.client import Display
from pywayland.protocol.wayland import WlCompositor, WlOutput, WlRegistry, WlShm

try:
	from pywayland.protocol.wlr_layer_shell_unstable_v1 import (
		ZwlrLayerShellV1,
		ZwlrLayerSurfaceV1,
	)
except ImportError as exc:  # pragma: no cover
	raise SystemExit(
		"Missing wlr layer shell protocol bindings. Install/generated bindings for "
		"zwlr_layer_shell_unstable_v1 are required."
	) from exc


@dataclass
class Globals:
	compositor: WlCompositor | None = None
	shm: WlShm | None = None
	output: WlOutput | None = None
	layer_shell: ZwlrLayerShellV1 | None = None


def probe_video(path: str) -> tuple[int, int, float]:
	cmd = [
		"ffprobe",
		"-v",
		"error",
		"-select_streams",
		"v:0",
		"-show_entries",
		"stream=width,height,r_frame_rate",
		"-of",
		"default=noprint_wrappers=1:nokey=1",
		path,
	]
	output = subprocess.check_output(cmd, text=True).strip().splitlines()
	if len(output) != 3:
		raise RuntimeError("Could not parse ffprobe output")
	width = int(output[0])
	height = int(output[1])
	num, den = output[2].split("/")
	fps = float(num) / float(den)
	return width, height, fps


def spawn_ffmpeg_reader(path: str, width: int, height: int) -> subprocess.Popen[bytes]:
	del width, height
	cmd = [
		"ffmpeg",
		"-hide_banner",
		"-loglevel",
		"error",
		"-i",
		path,
		"-vf",
		"zscale=matrixin=bt709:transferin=bt709:primariesin=bt709:matrix=bt709:transfer=bt709:primaries=bt709,format=bgra",
		"-f",
		"rawvideo",
		"-pix_fmt",
		"bgra",
		"-",
	]
	return subprocess.Popen(cmd, stdout=subprocess.PIPE)


def main() -> int:
	parser = argparse.ArgumentParser()
	parser.add_argument("video", nargs="?", default="walk_left.mov")
	args = parser.parse_args()

	video_path = os.path.abspath(args.video)
	if not os.path.exists(video_path):
		print(f"Video not found: {video_path}", file=sys.stderr)
		return 1

	width, height, fps = probe_video(video_path)
	frame_duration = 1.0 / fps if fps > 0 else 1.0 / 30.0
	stride = width * 4
	frame_size = stride * height

	display = Display()
	display.connect()

	globals_state = Globals()
	configured = False
	closed = False

	registry = display.get_registry()

	def handle_global(
		registry_obj: WlRegistry,
		name: int,
		interface: str,
		version: int,
	) -> None:
		del registry_obj
		if interface == "wl_compositor":
			globals_state.compositor = registry.bind(name, WlCompositor, min(version, 4))
		elif interface == "wl_shm":
			globals_state.shm = registry.bind(name, WlShm, 1)
		elif interface == "wl_output" and globals_state.output is None:
			globals_state.output = registry.bind(name, WlOutput, min(version, 3))
		elif interface == ZwlrLayerShellV1.name:
			globals_state.layer_shell = registry.bind(name, ZwlrLayerShellV1, 1)

	registry.dispatcher["global"] = handle_global

	display.roundtrip()

	if not globals_state.compositor or not globals_state.shm or not globals_state.layer_shell:
		print("Required Wayland globals missing (compositor/shm/layer_shell)", file=sys.stderr)
		return 1

	surface = globals_state.compositor.create_surface()
	layer_surface = globals_state.layer_shell.get_layer_surface(
		surface,
		globals_state.output,
		ZwlrLayerShellV1.layer.overlay,
		"py-blit-overlay",
	)
	layer_surface.set_size(width, height)
	layer_surface.set_anchor(
		ZwlrLayerSurfaceV1.anchor.top
		| ZwlrLayerSurfaceV1.anchor.bottom
		| ZwlrLayerSurfaceV1.anchor.left
		| ZwlrLayerSurfaceV1.anchor.right
	)
	layer_surface.set_exclusive_zone(-1)
	layer_surface.set_keyboard_interactivity(0)

	def on_configure(_layer_surface: ZwlrLayerSurfaceV1, serial: int, _w: int, _h: int) -> None:
		nonlocal configured
		_layer_surface.ack_configure(serial)
		configured = True

	def on_closed(_layer_surface: ZwlrLayerSurfaceV1) -> None:
		nonlocal closed
		closed = True

	layer_surface.dispatcher["configure"] = on_configure
	layer_surface.dispatcher["closed"] = on_closed

	surface.commit()
	display.roundtrip()

	if not configured or closed:
		return 1

	fd = os.memfd_create("pywayland-frame", os.MFD_CLOEXEC)
	os.ftruncate(fd, frame_size)
	shm_pool = globals_state.shm.create_pool(fd, frame_size)
	buffer = shm_pool.create_buffer(0, width, height, stride, WlShm.format.argb8888)

	ffmpeg_proc = spawn_ffmpeg_reader(video_path, width, height)
	if ffmpeg_proc.stdout is None:
		return 1

	with os.fdopen(os.dup(fd), "r+b", buffering=0) as mem:
		next_frame_time = time.monotonic()
		while not closed:
			frame = ffmpeg_proc.stdout.read(frame_size)
			if len(frame) < frame_size:
				break

			mem.seek(0)
			mem.write(frame)

			surface.attach(buffer, 0, 0)
			surface.damage_buffer(0, 0, width, height)
			surface.commit()
			display.flush()

			next_frame_time += frame_duration
			sleep_for = next_frame_time - time.monotonic()
			if sleep_for > 0:
				time.sleep(sleep_for)

	ffmpeg_proc.terminate()
	ffmpeg_proc.wait(timeout=2)

	buffer.destroy()
	shm_pool.destroy()
	os.close(fd)
	layer_surface.destroy()
	surface.destroy()
	display.disconnect()

	return 0


if __name__ == "__main__":
	raise SystemExit(main())
