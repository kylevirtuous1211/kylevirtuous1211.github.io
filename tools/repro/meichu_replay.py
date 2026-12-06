"""Replay the Meichu LSTM autoencoder on GeoLife trajectories and render the result as a video.

Run from the repo root, in a throwaway environment (never add these packages to tools/pyproject.toml):

    uv run --directory tools --with torch --with transformers \
        --with scikit-learn==1.3.2 --with joblib \
        python -I repro/meichu_replay.py --repo <meichu checkout> --geolife <GeoLife dir> \
        --user 001 --trajectories 3 --out <dir>

Everything that touches the model goes through the Meichu repo's own code: its GeoLife preprocessing
(`preprocess_data/preprocess_dataset.py`), its `TrajectoryAutoencoder`, its data split
(`model/dataloader.py`), its percentile threshold (`deploy/find_anomaly_threshold.py`, at that
function's default percentile), and its per-point scoring and path reconstruction
(`deploy/anomaly_visualization.py`). This script only picks trajectories and draws frames.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import inspect
import json
import shutil
import subprocess
import sys
import types
from datetime import datetime
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import imageio_ffmpeg  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import Normalize  # noqa: E402

from sitetools.assets import transcode_video  # noqa: E402
from sitetools.diagrams.style import FRAME, INK, MUTED  # noqa: E402

# The repo imports itself as the package `Dementia_Meichu` (its directory name on the training machine).
REPO_PACKAGE = "Dementia_Meichu"
CHECKPOINT = Path("checkpoints/lstm_deltas/checkpoint_epoch_23.pth")
# The repo's committed 99.9th percentile threshold for this checkpoint, printed next to ours for comparison.
COMMITTED_THRESHOLD = Path("checkpoints/lstm_deltas/threshold_percentile_e23_99_9.txt")
# Model hyperparameters, as hard-coded in the repo's deploy scripts (they must match training).
INPUT_DIM = 3
HIDDEN_DIM = 64
SEQUENCE_LENGTH = 50
# Larger than the repo's 128 only for speed; a percentile does not depend on the batch size.
THRESHOLD_BATCH_SIZE = 4096

# Trajectories short enough to animate point by point and long enough to hold several windows.
MIN_POINTS = 300
MAX_POINTS = 3000

FRAME_WIDTH_IN = 12.8
FRAME_HEIGHT_IN = 7.2
FRAME_DPI = 100
FPS = 24
DRAW_FRAMES = 84
HOLD_FRAMES = 36
CMAP = "plasma"
TRACE_COLOR = "#d9dce1"
# The site accent; the colormap's own yellow is unreadable as text on white.
FLAGGED_COLOR = "#c4622d"


def import_repo(repo: Path) -> types.SimpleNamespace:
    """Import the repo's modules under the package name they use for each other."""
    package = types.ModuleType(REPO_PACKAGE)
    package.__path__ = [str(repo)]
    sys.modules[REPO_PACKAGE] = package
    return types.SimpleNamespace(
        preprocess=importlib.import_module(f"{REPO_PACKAGE}.preprocess_data.preprocess_dataset"),
        lstm=importlib.import_module(f"{REPO_PACKAGE}.model.lstm"),
        dataloader=importlib.import_module(f"{REPO_PACKAGE}.model.dataloader"),
        threshold=importlib.import_module(f"{REPO_PACKAGE}.deploy.find_anomaly_threshold"),
        visualization=importlib.import_module(f"{REPO_PACKAGE}.deploy.anomaly_visualization"),
    )


def geolife_data_dir(geolife: Path) -> Path:
    """Accept the extracted archive's root, its `Geolife Trajectories 1.3` folder, or its `Data` folder."""
    for candidate in (geolife, geolife / "Data", geolife / "Geolife Trajectories 1.3" / "Data"):
        if any(candidate.glob("*/Trajectory/*.plt")):
            return candidate
    raise FileNotFoundError(f"no GeoLife */Trajectory/*.plt files under {geolife}")


def preprocess(repo_modules: types.SimpleNamespace, data_dir: Path, processed_dir: Path) -> None:
    """Run the repo's GeoLife preprocessing once: scaled deltas per trajectory, plus the fitted scaler."""
    if (processed_dir / "scaler.gz").exists():
        print(f"Reusing preprocessed GeoLife in {processed_dir}")
        return
    repo_modules.preprocess.preprocess_geolife_data(str(data_dir), str(processed_dir))


def load_model(repo_modules: types.SimpleNamespace, repo: Path):
    import torch

    model = repo_modules.lstm.TrajectoryAutoencoder(INPUT_DIM, HIDDEN_DIM)
    model.load_state_dict(torch.load(repo / CHECKPOINT, map_location="cpu"))
    model.eval()
    return model


def default_percentile(repo_modules: types.SimpleNamespace) -> float:
    signature = inspect.signature(repo_modules.threshold.calculate_threshold_percentile)
    return float(signature.parameters["percentile"].default)


def compute_threshold(repo_modules: types.SimpleNamespace, model, processed_dir: Path, percentile: float) -> float:
    """The repo's percentile threshold over the train split of the repo's own 80/10/10 split of GeoLife.

    `get_dataloaders` seeds and splits exactly as in training; its loaders use worker processes,
    which cannot re-import the aliased repo package on Windows, so the train split is read here
    in-process instead. Cached, because one pass over about 19 million windows takes a while.
    """
    import torch
    from torch.utils.data import DataLoader

    checkpoint_hash = hashlib.sha256((processed_dir.parent / "checkpoint.sha").read_bytes()).hexdigest()[:16]
    cache = processed_dir / f"threshold_p{percentile:g}_{checkpoint_hash}.json"
    if cache.exists():
        return json.loads(cache.read_text())["threshold"]

    train_loader, _, _ = repo_modules.dataloader.get_dataloaders(
        str(processed_dir), SEQUENCE_LENGTH, THRESHOLD_BATCH_SIZE
    )
    in_process_loader = DataLoader(train_loader.dataset, batch_size=THRESHOLD_BATCH_SIZE, shuffle=False)
    print(f"Train split: {len(train_loader.dataset)} windows")
    with torch.inference_mode():
        threshold = float(
            repo_modules.threshold.calculate_threshold_percentile(
                model, in_process_loader, torch.device("cpu"), percentile=percentile
            )
        )
    cache.write_text(json.dumps({"threshold": threshold, "percentile": percentile}))
    return threshold


def score_trajectory(repo_modules: types.SimpleNamespace, model, scaled_deltas: np.ndarray, scaler):
    import torch

    sequences = repo_modules.visualization.create_sequences_from_data(scaled_deltas, SEQUENCE_LENGTH)
    point_scores = repo_modules.visualization.get_point_anomaly_scores(
        model, sequences, torch.device("cpu"), SEQUENCE_LENGTH
    )
    path = repo_modules.visualization.reconstruct_path_from_deltas(scaled_deltas, scaler)
    return path, point_scores


def trip_title(name: str) -> str:
    """GeoLife names each trip by its start time in GMT, e.g. 20081111234235 -> 11 Nov 2008, 23:42 GMT."""
    started = datetime.strptime(name, "%Y%m%d%H%M%S")
    return f"{started.day} {started:%b %Y, %H:%M} GMT"


def pick_trajectories(scored: dict[str, tuple], threshold: float, count: int) -> list[str]:
    """The `count` trajectories with the most points above the threshold, ties broken by name."""
    flagged = {name: int((scores > threshold).sum()) for name, (_, scores) in scored.items()}
    return sorted(flagged, key=lambda name: (-flagged[name], name))[:count]


def draw_frames(
    trajectories: list[tuple[str, np.ndarray, np.ndarray]], threshold: float, percentile: float, frames_dir: Path
) -> Path:
    """Color each trajectory point by point, the way the repo's heatmap colors it, then hold the result."""
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)
    # The repo's heatmap colors sqrt(score) from 0 to sqrt(2 x threshold); the threshold sits at 71% of the bar.
    norm = Normalize(vmin=0, vmax=float(np.sqrt(threshold * 2)))
    cmap = plt.get_cmap(CMAP)
    frame_index = 0
    last_frame = frames_dir / "last.png"

    plt.rcParams.update({"font.family": "DejaVu Sans"})
    for trajectory_number, (name, path, scores) in enumerate(trajectories, start=1):
        latitudes, longitudes = path[:, 0], path[:, 1]
        color_values = np.sqrt(scores)
        above = scores > threshold

        figure = plt.figure(figsize=(FRAME_WIDTH_IN, FRAME_HEIGHT_IN), dpi=FRAME_DPI, facecolor="white")
        axes = figure.add_axes((0.04, 0.06, 0.58, 0.88))
        axes.set_aspect("equal", adjustable="datalim")
        axes.plot(longitudes, latitudes, color=TRACE_COLOR, linewidth=2.0, solid_capstyle="round", zorder=1)
        points = axes.scatter([], [], c=[], cmap=cmap, norm=norm, s=16, linewidths=0, zorder=2)
        head = axes.scatter([], [], s=90, facecolors="none", edgecolors=INK, linewidths=1.6, zorder=3)
        axes.scatter([longitudes[0]], [latitudes[0]], s=60, color=INK, marker="o", zorder=4)
        axes.set_xticks([])
        axes.set_yticks([])
        for spine in axes.spines.values():
            spine.set_color(FRAME)

        figure.text(0.66, 0.90, f"GeoLife user 001 · trip {trajectory_number} of {len(trajectories)}",
                    fontsize=13, color=MUTED, va="top")
        figure.text(0.66, 0.85, trip_title(name), fontsize=18, color=INK, fontweight="bold", va="top")
        counter = figure.text(0.66, 0.74, "", fontsize=15, color=INK, va="top")
        flagged_text = figure.text(0.66, 0.685, "", fontsize=15, color=INK, fontweight="bold", va="top")
        figure.text(0.66, 0.58,
                    "Each point is colored by the worst\nreconstruction error of any 50-step\n"
                    "window it belongs to. Black dot: start.",
                    fontsize=12.5, color=MUTED, linespacing=1.5, va="top")
        figure.text(0.66, 0.43,
                    f"Threshold: the repo's default {percentile:g}th\npercentile of training-window errors.",
                    fontsize=12.5, color=MUTED, linespacing=1.5, va="top")

        colorbar_axes = figure.add_axes((0.66, 0.2, 0.28, 0.035))
        colorbar = figure.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), cax=colorbar_axes,
                                   orientation="horizontal")
        colorbar.outline.set_edgecolor(FRAME)
        colorbar.set_ticks([0, float(np.sqrt(threshold))])
        colorbar.set_ticklabels(["0", "threshold"])
        colorbar.ax.tick_params(labelsize=11.5, colors=INK)
        colorbar.ax.axvline(float(np.sqrt(threshold)), color=INK, linewidth=1.6)
        figure.text(0.66, 0.29, "sqrt(reconstruction error)", fontsize=11.5, color=MUTED, va="top")

        point_count = len(scores)
        for step in range(1, DRAW_FRAMES + HOLD_FRAMES + 1):
            shown = point_count if step >= DRAW_FRAMES else max(1, round(point_count * step / DRAW_FRAMES))
            # Draw the worst points last, so a short flagged stretch is not buried under the ordinary points around it.
            order = np.argsort(color_values[:shown], kind="stable")
            points.set_offsets(np.column_stack([longitudes[:shown][order], latitudes[:shown][order]]))
            points.set_array(color_values[:shown][order])
            head.set_offsets([[longitudes[shown - 1], latitudes[shown - 1]]] if shown < point_count else np.empty((0, 2)))
            counter.set_text(f"{shown:,} of {point_count:,} points")
            flagged_count = int(above[:shown].sum())
            flagged_text.set_text(f"{flagged_count:,} above the threshold")
            flagged_text.set_color(FLAGGED_COLOR if flagged_count else INK)
            frame_path = frames_dir / f"frame_{frame_index:05d}.png"
            figure.savefig(frame_path, dpi=FRAME_DPI, facecolor="white")
            frame_index += 1
        shutil.copyfile(frame_path, last_frame)
        plt.close(figure)
    return last_frame


def encode(frames_dir: Path, dest: Path) -> Path:
    """Frames to a near-lossless intermediate, then through the site's own `transcode_video`."""
    intermediate = frames_dir / "frames.mp4"
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y",
        "-framerate", str(FPS), "-i", str(frames_dir / "frame_%05d.png"),
        "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", str(intermediate),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr.strip()}")
    return transcode_video(intermediate, dest)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, required=True, help="Meichu checkout")
    parser.add_argument("--geolife", type=Path, required=True, help="extracted GeoLife Trajectories 1.3")
    parser.add_argument("--user", default="001")
    parser.add_argument("--trajectories", type=int, default=3)
    parser.add_argument("--ids", nargs="*", help="trajectory names to replay instead of the most-flagged ones")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--work", type=Path, help="where preprocessed GeoLife is kept (default: <out>/work)")
    args = parser.parse_args(argv)

    import joblib

    repo = args.repo.resolve()
    work = (args.work or args.out / "work").resolve()
    processed_dir = work / "processed_scaled_deltas"
    work.mkdir(parents=True, exist_ok=True)
    (work / "checkpoint.sha").write_text(hashlib.sha256((repo / CHECKPOINT).read_bytes()).hexdigest())

    repo_modules = import_repo(repo)
    preprocess(repo_modules, geolife_data_dir(args.geolife.resolve()), processed_dir)
    # Checked before the long threshold pass, so a mistyped trip name fails in seconds.
    npy_files = sorted((processed_dir / args.user).glob("*.npy"))
    if args.ids:
        missing = sorted(set(args.ids) - {npy_file.stem for npy_file in npy_files})
        if missing:
            parser.error(f"--ids not found for user {args.user} in {processed_dir / args.user}: {', '.join(missing)}")
    model = load_model(repo_modules, repo)
    scaler = joblib.load(processed_dir / "scaler.gz")

    percentile = default_percentile(repo_modules)
    threshold = compute_threshold(repo_modules, model, processed_dir, percentile)
    committed = (repo / COMMITTED_THRESHOLD).read_text().strip()
    print(f"Threshold ({percentile:g}th percentile of train-split window errors): {threshold:.6f}")
    print(f"Repo's committed {COMMITTED_THRESHOLD.name}: {committed}")

    scored = {}
    for npy_file in npy_files:
        scaled_deltas = np.load(npy_file)
        if args.ids and npy_file.stem not in args.ids:
            continue
        if not args.ids and not MIN_POINTS <= len(scaled_deltas) <= MAX_POINTS:
            continue
        scored[npy_file.stem] = score_trajectory(repo_modules, model, scaled_deltas, scaler)
    chosen = args.ids or pick_trajectories(scored, threshold, args.trajectories)
    for name in chosen:
        _, scores = scored[name]
        print(f"{args.user}/{name}: {len(scores)} points, {int((scores > threshold).sum())} above the threshold, "
              f"max error {scores.max():.4f}")

    trajectories = [(name, *scored[name]) for name in chosen]
    last_frame = draw_frames(trajectories, threshold, percentile, work / "frames")
    args.out.mkdir(parents=True, exist_ok=True)
    poster = args.out / "meichu-replay-last.png"
    shutil.copyfile(last_frame, poster)
    video = encode(work / "frames", args.out / "meichu-replay.mp4")
    summary = {
        "user": args.user, "trajectories": chosen, "percentile": percentile,
        "threshold": threshold, "committed_threshold": float(committed), "video": str(video),
    }
    (args.out / "meichu-replay.json").write_text(json.dumps(summary, indent=2))
    print(f"Wrote {video} ({video.stat().st_size / 1024 / 1024:.2f} MB) and {poster}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
