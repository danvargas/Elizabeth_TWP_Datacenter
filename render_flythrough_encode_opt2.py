import bpy
import json
import math
import os
import sys
import time
import numpy as np
from mathutils import Vector

# ==============================================================================
# Elizabeth Township (Henderson Road) 25-Second Cinematic 3D Drone Flythrough
# Loads existing elizabeth_twp_datacenter_opt2.blend -> adds smooth spline drone cam
# Renders with Cycles Apple Silicon Metal GPU + MetalRT + Persistent Data + OIDN
# Encodes QuickTime/PowerPoint-ready H.264 MP4 with town-hall disclaimer HUD.
#
# CLI usage (flags after `--`):
#   blender -b -P render_flythrough.py -- --keyframes-only
#   blender -b -P render_flythrough.py -- --samples 28 --fps 24 --duration 25
# ==============================================================================

BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
GIS_DIR     = os.path.join(BASE_DIR, "gis")
RENDER_DIR  = os.path.join(BASE_DIR, "renders")
FRAMES_DIR  = os.path.join(RENDER_DIR, "flythrough_frames_opt2")
BLEND_PATH  = os.path.join(BASE_DIR, "elizabeth_twp_datacenter_opt2.blend")
OUTPUT_MP4  = os.path.join(RENDER_DIR, "elizabeth_twp_drone_flythrough_opt2_1080p.mp4")

os.makedirs(RENDER_DIR, exist_ok=True)
os.makedirs(FRAMES_DIR, exist_ok=True)

def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {
        "res_x": 1920,
        "res_y": 1080,
        "samples": 28,
        "fps": 24,
        "duration": 25.0,
        "keyframes_only": False,
        "encode_only": False,
        "start_frame": None,
        "end_frame": None,
    }
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--res" and i + 1 < len(argv):
            w, h = argv[i + 1].lower().split("x")
            opts["res_x"], opts["res_y"] = int(w), int(h); i += 2
        elif a == "--samples" and i + 1 < len(argv):
            opts["samples"] = int(argv[i + 1]); i += 2
        elif a == "--fps" and i + 1 < len(argv):
            opts["fps"] = int(argv[i + 1]); i += 2
        elif a == "--duration" and i + 1 < len(argv):
            opts["duration"] = float(argv[i + 1]); i += 2
        elif a == "--keyframes-only":
            opts["keyframes_only"] = True; i += 1
        elif a == "--encode-only":
            opts["encode_only"] = True; i += 1
        elif a == "--start" and i + 1 < len(argv):
            opts["start_frame"] = int(argv[i + 1]); i += 2
        elif a == "--end" and i + 1 < len(argv):
            opts["end_frame"] = int(argv[i + 1]); i += 2
        else:
            i += 1
    return opts

OPTS = parse_args()

# Load DEM metadata for terrain-safe altitude computation
with open(os.path.join(GIS_DIR, "site_meta.json")) as f:
    META = json.load(f)
DEM_RAW = np.load(os.path.join(GIS_DIR, "dem_elev_m.npy")).astype(np.float32)
DEM_H, DEM_W = DEM_RAW.shape
WIDTH_M  = float(META["width_m"])
HEIGHT_M = float(META["height_m"])
Z_BASE   = float(np.nanmin(DEM_RAW))

def uv_to_xy(u, v):
    return (u - 0.5) * WIDTH_M, (0.5 - v) * HEIGHT_M

def get_elev_uv(u, v):
    u = max(0.0, min(1.0, u))
    v = max(0.0, min(1.0, v))
    fx = u * (DEM_W - 1)
    fy = v * (DEM_H - 1)
    x0, y0 = int(math.floor(fx)), int(math.floor(fy))
    x1, y1 = min(x0 + 1, DEM_W - 1), min(y0 + 1, DEM_H - 1)
    dx, dy = fx - x0, fy - y0
    z = (float(DEM_RAW[y0, x0]) * (1 - dx) * (1 - dy) +
         float(DEM_RAW[y0, x1]) * dx * (1 - dy) +
         float(DEM_RAW[y1, x0]) * (1 - dx) * dy +
         float(DEM_RAW[y1, x1]) * dx * dy)
    return z - Z_BASE

def catmull_rom(pts, t_norm):
    """Smooth C1 Catmull-Rom spline evaluation across 3D waypoints (t_norm in [0, 1])."""
    n = len(pts) - 1
    s = max(0.0, min(1.0, t_norm)) * n
    idx = min(int(math.floor(s)), n - 1)
    u = s - idx
    p0 = pts[max(0, idx - 1)]
    p1 = pts[idx]
    p2 = pts[min(n, idx + 1)]
    p3 = pts[min(n, idx + 2)]
    u2 = u * u
    u3 = u2 * u
    return 0.5 * (
        (2.0 * p1) +
        (-p0 + p2) * u +
        (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2 +
        (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
    )

def smooth_ease(t):
    """Gentle cinematic S-curve ease-in/out at start and end of flight."""
    # Blend 35% smoothstep with 65% linear so cruise speed stays steady & graceful
    s = t * t * (3.0 - 2.0 * t)
    return 0.65 * t + 0.35 * s

def configure_metal_cycles(scene):
    scene.render.engine = 'CYCLES'
    cp = bpy.context.preferences.addons["cycles"].preferences
    gpu_active = False
    backends = ["METAL", "OPTIX", "CUDA", "HIP", "ONEAPI"] if sys.platform == "darwin" else ["OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"]
    for backend in backends:
        try:
            cp.compute_device_type = backend
            cp.refresh_devices()
            devs = [d for d in cp.get_devices_for_type(backend) if d.type == backend]
            if devs:
                for d in cp.devices:
                    d.use = (d.type == backend)
                if backend == "METAL" and hasattr(cp, "metalrt"):
                    cp.metalrt = 'ON'
                scene.cycles.device = 'GPU'
                gpu_active = True
                print(f"[Flythrough] Enabled GPU backend={backend}, devices={[d.name for d in devs]}"
                      + (f", metalrt={cp.metalrt}" if backend == "METAL" and hasattr(cp, "metalrt") else ""))
                break
        except Exception:
            continue

    if not gpu_active:
        scene.cycles.device = 'CPU'
        print("[Flythrough] Using CPU fallback")

    scene.render.resolution_x = OPTS["res_x"]
    scene.render.resolution_y = OPTS["res_y"]
    scene.render.resolution_percentage = 100
    scene.render.fps = OPTS["fps"]
    scene.render.use_persistent_data = True  # Keeps BVH & 4K satellite image resident across all frames!
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.compression = 15

    scene.cycles.samples = OPTS["samples"]
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.025
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    try:
        scene.cycles.denoising_prefilter = 'ACCURATE'
    except Exception:
        pass
    if hasattr(scene.cycles, "denoising_use_gpu"):
        scene.cycles.denoising_use_gpu = gpu_active

    # Fast, clean animation bounces
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 2
    scene.cycles.transparent_max_bounces = 4
    scene.cycles.volume_bounces = 0
    scene.cycles.use_animated_seed = True  # Prevents static noise patterns between frames
    return gpu_active

def build_drone_camera(scene, total_frames):
    # Remove any prior drone camera so re-runs stay clean
    old_cam = bpy.data.objects.get("Cam_05_Drone_Flythrough")
    if old_cam:
        bpy.data.objects.remove(old_cam, do_unlink=True)

    cam_col = bpy.data.collections.get("10_Cameras") or scene.collection
    cam_data = bpy.data.cameras.new("Cam_05_Drone_Flythrough")
    cam_data.lens = 30.0  # Cinematic wide architectural drone lens
    cam_data.clip_start = 1.0
    cam_data.clip_end = 15000.0
    cam_obj = bpy.data.objects.new("Cam_05_Drone_Flythrough", cam_data)
    cam_col.objects.link(cam_obj)

    # Smooth 7-waypoint orbital peninsula sweep:
    # 1. High SW River Approach -> 2. Western Ridge / Berm / Homes -> 3. Bloom North & South Pass
    # 4. NW Horseshoe Rim -> 5. NE Enclosed Engines & Data Centers -> 6. Eastern River Bend -> 7. SE Grand Reveal
    cam_uv_alt = [
        (0.18, 0.84, 520.0),   # 0:00 Establishing SW aerial over Youghiogheny River
        (0.24, 0.66, 210.0),   # 0:04 Descending toward western residential ridge & berm
        (0.28, 0.44, 125.0),   # 0:08 Low cinematic pass over Mount Vernon ridge, 10-ft berm & Bloom North
        (0.36, 0.25, 165.0),   # 0:12 Sweeping around NW river bend toward Central Power Gen & DC rows
        (0.56, 0.16, 215.0),   # 0:16 Gliding along northern horseshoe over NE Enclosed Engines (109 ac)
        (0.80, 0.34, 240.0),   # 0:20 Sweeping down eastern Youghiogheny River bend past 14 Data Centers
        (0.70, 0.76, 460.0),   # 0:25 Grand pull-back reveal of full peninsula & preserved landfill
    ]
    tgt_uv_alt = [
        (0.54, 0.46,  10.0),   # Center of peninsula
        (0.45, 0.50,  10.0),   # Berm + Bloom South / North
        (0.48, 0.43,  12.0),   # Bloom North + Central Power Gen stacks
        (0.54, 0.40,  14.0),   # Central Power Gen + upper Data Centers
        (0.60, 0.39,  12.0),   # NE Enclosed Engines + central Data Center array
        (0.61, 0.50,  10.0),   # 14 Data Centers + Deed-Restricted Landfill
        (0.54, 0.45,  10.0),   # Full horseshoe peninsula grand overview
    ]

    cam_pts = [Vector((*uv_to_xy(u, v), get_elev_uv(u, v) + dz)) for u, v, dz in cam_uv_alt]
    tgt_pts = [Vector((*uv_to_xy(u, v), get_elev_uv(u, v) + dz)) for u, v, dz in tgt_uv_alt]

    scene.frame_start = 1
    scene.frame_end   = total_frames

    # Bake smooth per-frame transforms directly onto the camera
    for f in range(1, total_frames + 1):
        t = (f - 1) / max(1, total_frames - 1)
        te = smooth_ease(t)
        pos = catmull_rom(cam_pts, te)
        tgt = catmull_rom(tgt_pts, te)
        # Ensure camera always stays safely above terrain + trees
        u_cur = pos.x / WIDTH_M + 0.5
        v_cur = 0.5 - pos.y / HEIGHT_M
        min_z = get_elev_uv(u_cur, v_cur) + 45.0
        if pos.z < min_z:
            pos.z = min_z
        cam_obj.location = pos
        direction = tgt - pos
        cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
        cam_obj.keyframe_insert(data_path="location", frame=f)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=f)

    # Set clean atmospheric mist haze & hide View-3-only acoustic rings for the flythrough
    col_rings = bpy.data.collections.get("08_Noise_and_Setback_Overlays")
    if col_rings:
        col_rings.hide_render = True
        col_rings.hide_viewport = True

    # Subtle aerial perspective haze (0.16) works cleanly on both Blender 4.3 & 5.2+
    nt = getattr(scene, "compositing_node_group", None) or getattr(scene, "node_tree", None)
    if nt:
        for n in nt.nodes:
            if n.type == 'MATH' and n.operation == 'MULTIPLY':
                n.inputs[1].default_value = 0.16

    scene.camera = cam_obj
    return cam_obj

def encode_mp4_via_blender_vse(frames_dir, output_mp4, fps, res_x, res_y, total_frames, overlay_dir=None):
    """Encodes PNG frames into a universally compatible H.264 MP4 using Blender's built-in FFmpeg."""
    vse_scene = bpy.data.scenes.new("Flythrough_Encode_VSE")
    vse_scene.render.resolution_x = res_x
    vse_scene.render.resolution_y = res_y
    vse_scene.render.resolution_percentage = 100
    vse_scene.render.fps = fps
    vse_scene.frame_start = 1
    vse_scene.frame_end = total_frames
    vse_scene.view_settings.view_transform = 'Standard'
    vse_scene.view_settings.look = 'None'
    vse_scene.view_settings.exposure = 0.0

    vse_scene.sequence_editor_create()
    src_dir = overlay_dir if overlay_dir else frames_dir
    files = sorted([f for f in os.listdir(src_dir) if f.startswith("frame_") and f.endswith(".png")])
    if not files:
        raise RuntimeError(f"No frames found in {src_dir}")

    # Blender 5 renamed `sequences` to `strips`.
    editor = vse_scene.sequence_editor
    strips = editor.strips if hasattr(editor, "strips") else editor.sequences
    seq = strips.new_image(
        name="FlythroughFrames",
        filepath=os.path.join(src_dir, files[0]),
        channel=1,
        frame_start=1,
    )
    for fn in files[1:]:
        seq.elements.append(fn)

    if hasattr(vse_scene.render.image_settings, "media_type"):
        vse_scene.render.image_settings.media_type = 'VIDEO'
    vse_scene.render.image_settings.file_format = 'FFMPEG'
    vse_scene.render.ffmpeg.format = 'MPEG4'
    vse_scene.render.ffmpeg.codec = 'H264'
    vse_scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    vse_scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    vse_scene.render.ffmpeg.gopsize = fps // 2
    vse_scene.render.ffmpeg.audio_codec = 'NONE'
    vse_scene.render.filepath = output_mp4

    _win = bpy.context.window_manager.windows[0]
    _win.scene = vse_scene
    print(f"[Encode] Writing H.264 MP4 ({len(files)} frames @ {fps}fps) -> {output_mp4}")
    t0 = time.perf_counter()
    with bpy.context.temp_override(window=_win, scene=vse_scene):
        bpy.ops.render.render(animation=True)
    print(f"[Encode] Done in {time.perf_counter() - t0:.1f}s ({os.path.getsize(output_mp4)/(1024*1024):.1f} MB)")

def main():
    total_frames = int(round(OPTS["duration"] * OPTS["fps"]))
    print(f"[Flythrough] Loading {BLEND_PATH} ({OPTS['res_x']}x{OPTS['res_y']}, {OPTS['samples']} samples, {OPTS['duration']}s @ {OPTS['fps']}fps = {total_frames} frames)")
    bpy.ops.wm.open_mainfile(filepath=BLEND_PATH)
    scene = bpy.context.scene
    configure_metal_cycles(scene)
    build_drone_camera(scene, total_frames)

    if OPTS["encode_only"]:
        ov_dir = os.path.join(RENDER_DIR, "flythrough_frames_opt2_hud")
        src = ov_dir if os.path.isdir(ov_dir) and len(os.listdir(ov_dir)) >= total_frames else FRAMES_DIR
        encode_mp4_via_blender_vse(FRAMES_DIR, OUTPUT_MP4, OPTS["fps"], OPTS["res_x"], OPTS["res_y"], total_frames, overlay_dir=src)
        return

    if OPTS["keyframes_only"]:
        key_frames = [1, int(total_frames * 0.25), int(total_frames * 0.50), int(total_frames * 0.75), total_frames]
        times = []
        for idx, kf in enumerate(key_frames, 1):
            scene.frame_set(kf)
            out_p = os.path.join(RENDER_DIR, f"flythrough_preview_k{idx}_f{kf:04d}.png")
            scene.render.filepath = out_p
            t0 = time.perf_counter()
            bpy.ops.render.render(write_still=True)
            dt = time.perf_counter() - t0
            times.append(dt)
            print(f"[Keyframe {idx}/5] frame={kf}/{total_frames} rendered in {dt:.2f}s -> {out_p}")
        avg_warm = sum(times[1:]) / max(1, len(times[1:]))
        est_min = (avg_warm * total_frames) / 60.0
        print(f"[Benchmark] Warm frame avg = {avg_warm:.2f}s/frame -> estimated {total_frames}-frame full render = {est_min:.1f} min")
        return

    f_start = OPTS["start_frame"] or 1
    f_end   = OPTS["end_frame"] or total_frames
    t_all = time.perf_counter()
    rendered_cnt = 0
    for f in range(f_start, f_end + 1):
        out_p = os.path.join(FRAMES_DIR, f"frame_{f:04d}.png")
        # Resume an interrupted run, but never reuse frames rendered from an older scene file.
        if (os.path.exists(out_p) and os.path.getsize(out_p) > 20000
                and os.path.getmtime(out_p) > os.path.getmtime(BLEND_PATH)):
            continue
        scene.frame_set(f)
        scene.render.filepath = out_p
        t0 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        dt = time.perf_counter() - t0
        rendered_cnt += 1
        if rendered_cnt == 1 or f % 24 == 0 or f == f_end:
            elapsed = time.perf_counter() - t_all
            rate = elapsed / max(1, rendered_cnt)
            rem_frames = f_end - f
            print(f"[Flythrough] Frame {f:04d}/{f_end} ({dt:.2f}s, avg {rate:.2f}s/f, ~{(rem_frames*rate)/60.0:.1f}m left)")

    print(f"[Flythrough] All frames rendered in {(time.perf_counter()-t_all)/60.0:.1f} min!")

if __name__ == "__main__":
    main()
