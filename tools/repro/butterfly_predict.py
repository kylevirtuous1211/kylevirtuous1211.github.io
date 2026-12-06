"""Run the submitted Butterfly model on a few challenge images and draw the predictions as a grid.

Run from the repo root, in a throwaway environment (never add these packages to tools/pyproject.toml):

    uv run --directory tools --with torch --with transformers \
        --with scikit-learn==1.3.2 --with joblib \
        python -I repro/butterfly_predict.py --repo <butterfly checkout> --images <dir> \
        --labels <butterfly_anomaly_train.csv> --out <png>

The model is the repo's own `submission/submission_DINO_svm/model.py`, used exactly as Codabench
uses it: `Model()`, `load()`, then `predict(PIL image)` per image, which returns the hybrid
probability from DINOv2-base features and the pickled classifier `clf.pkl` next to it.

Two stand-ins, both injected only into model.py:
- `torchvision` is not an approved dependency, and model.py uses it only for
  `transforms.Compose([Resize((224, 224)), ToTensor(), Normalize(mean, std)])` on a PIL image.
  `TORCHVISION_STAND_IN` reimplements exactly those three steps the way torchvision does them for
  PIL input; the probabilities match the earlier run with real torchvision to every printed digit.
- `load()` unpickles `clf.pkl`; this script swaps in an unpickler that resolves only the exact
  globals a `pickletools` audit of clf.pkl found.
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import pickle
import sys
import types
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image, ImageOps  # noqa: E402

from sitetools.diagrams.style import FRAME, INK, MUTED  # noqa: E402

MODEL_PY = Path("submission/submission_DINO_svm/model.py")
COLUMNS = 3
FIG_WIDTH_IN = 7.0
DPI = 200
TILE_PIXELS = 900  # longest side of each thumbnail before matplotlib places it


class AllowListUnpickler(pickle.Unpickler):
    """Resolves only the globals a pickletools audit (no execution) found in clf.pkl; anything else is refused.

    Allowing whole packages would not be enough: NumPy alone has importable functions that call exec.
    The exact list changes nothing for the real file and refuses every global it does not name. The
    classes on it still run their own `__setstate__` code, so this narrows what a pickle can reach;
    it is not a security boundary for an untrusted pickle.
    """

    ALLOWED_GLOBALS = frozenset({
        ("numpy", "dtype"),
        ("numpy", "ndarray"),
        ("numpy.core.multiarray", "_reconstruct"),
        ("numpy.core.multiarray", "scalar"),
        ("sklearn.calibration", "CalibratedClassifierCV"),
        ("sklearn.calibration", "_CalibratedClassifier"),
        ("sklearn.calibration", "_SigmoidCalibration"),
        ("sklearn.linear_model._sgd_fast", "Log"),
        ("sklearn.linear_model._stochastic_gradient", "SGDClassifier"),
    })

    def find_class(self, module: str, name: str):
        if (module, name) not in self.ALLOWED_GLOBALS:
            raise pickle.UnpicklingError(f"refusing to unpickle {module}.{name}")
        return super().find_class(module, name)


# Stands in for the `pickle` module inside model.py, so its own `pickle.load(f)` uses the allow-list.
SAFE_PICKLE = types.SimpleNamespace(load=lambda handle: AllowListUnpickler(handle).load())


class _Compose:
    def __init__(self, steps):
        self.steps = steps

    def __call__(self, value):
        for step in self.steps:
            value = step(value)
        return value


class _Resize:
    """torchvision's Resize((height, width)) on a PIL image: PIL's own bilinear resize."""

    def __init__(self, size):
        self.height, self.width = size

    def __call__(self, image):
        return image.resize((self.width, self.height), Image.Resampling.BILINEAR)


class _ToTensor:
    """torchvision's ToTensor on an RGB PIL image: HWC uint8 to CHW float32 in [0, 1]."""

    def __call__(self, image):
        import numpy as np
        import torch

        pixels = torch.from_numpy(np.array(image, np.uint8, copy=True))
        return pixels.permute((2, 0, 1)).contiguous().to(dtype=torch.float32).div(255)


class _Normalize:
    """torchvision's Normalize: subtract the per-channel mean, then divide by the per-channel std."""

    def __init__(self, mean, std):
        self.mean, self.std = mean, std

    def __call__(self, tensor):
        import torch

        mean = torch.as_tensor(self.mean, dtype=tensor.dtype).view(-1, 1, 1)
        std = torch.as_tensor(self.std, dtype=tensor.dtype).view(-1, 1, 1)
        return tensor.sub(mean).div(std)


TORCHVISION_STAND_IN = types.ModuleType("torchvision")
TORCHVISION_STAND_IN.transforms = types.SimpleNamespace(
    Compose=_Compose, Resize=_Resize, ToTensor=_ToTensor, Normalize=_Normalize
)


def load_submission_model(repo: Path):
    """Import the submission's model.py from its own folder, so `load()` finds clf.pkl beside it."""
    spec = importlib.util.spec_from_file_location("butterfly_submission_model", repo / MODEL_PY)
    module = importlib.util.module_from_spec(spec)
    # transformers probes for torchvision while it imports; let it see the real (absent) package first.
    from transformers import AutoModel  # noqa: F401

    # model.py's `from torchvision import transforms` finds the stand-in, which is removed again right after.
    previous = sys.modules.get("torchvision")
    sys.modules["torchvision"] = TORCHVISION_STAND_IN
    try:
        spec.loader.exec_module(module)
    finally:
        if previous is None:
            sys.modules.pop("torchvision", None)
        else:
            sys.modules["torchvision"] = previous
    module.pickle = SAFE_PICKLE
    model = module.Model()
    model.load()
    return model


def read_labels(labels_csv: Path) -> dict[str, str]:
    with labels_csv.open(newline="", encoding="utf-8") as handle:
        return {row["filename"]: row["hybrid_stat"] for row in csv.DictReader(handle)}


def predict_all(model, images: list[Path], labels: dict[str, str]) -> list[dict]:
    predictions = []
    for image_path in images:
        if image_path.name not in labels:
            raise KeyError(f"{image_path.name} has no row in the labels CSV")
        with Image.open(image_path) as image:
            probability = float(model.predict(image.convert("RGB")))
        predictions.append({"image": image_path.name, "label": labels[image_path.name], "p_hybrid": probability})
        print(f"{image_path.name}: label {labels[image_path.name]}, P(hybrid) = {probability:.4f}")
    return predictions


def draw_grid(images: dict[str, Path], predictions: list[dict], dest: Path) -> Path:
    rows = (len(predictions) + COLUMNS - 1) // COLUMNS
    plt.rcParams.update({"font.family": "DejaVu Sans"})
    figure, axes_grid = plt.subplots(
        rows, COLUMNS, figsize=(FIG_WIDTH_IN, rows * 2.05), dpi=DPI, facecolor="white", squeeze=False
    )
    for axes in axes_grid.flat:
        axes.axis("off")
    for axes, prediction in zip(axes_grid.flat, predictions):
        with Image.open(images[prediction["image"]]) as image:
            thumbnail = ImageOps.exif_transpose(image).convert("RGB")
            thumbnail.thumbnail((TILE_PIXELS, TILE_PIXELS), Image.Resampling.LANCZOS)
        axes.imshow(thumbnail)
        axes.axis("on")
        axes.set_xticks([])
        axes.set_yticks([])
        for spine in axes.spines.values():
            spine.set_color(FRAME)
            spine.set_linewidth(0.6)
        is_hybrid = prediction["label"] == "hybrid"
        axes.set_title(
            f"P(hybrid) = {prediction['p_hybrid']:.2f}",
            fontsize=8.0, color=INK, fontweight="bold", pad=3,
        )
        axes.set_xlabel(
            f"{Path(prediction['image']).stem} · labeled {'hybrid' if is_hybrid else 'non-hybrid'}",
            fontsize=6.4, color=MUTED, labelpad=3,
        )
    figure.tight_layout(pad=0.4, h_pad=0.9, w_pad=0.6)
    dest.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(dest, dpi=DPI, facecolor="white", metadata={"Software": None})
    plt.close(figure)
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--repo", type=Path, required=True, help="Butterfly checkout")
    parser.add_argument("--images", type=Path, required=True, help="folder of challenge images (.jpg)")
    parser.add_argument("--labels", type=Path, required=True, help="butterfly_anomaly_train.csv")
    parser.add_argument("--out", type=Path, required=True, help="grid PNG to write")
    args = parser.parse_args(argv)

    labels = read_labels(args.labels)
    image_paths = sorted(args.images.glob("*.jpg"))
    # Hybrids first, then non-hybrids, each by name, so the grid reads as two rows.
    image_paths.sort(key=lambda path: (labels.get(path.name) != "hybrid", path.name))
    model = load_submission_model(args.repo.resolve())
    predictions = predict_all(model, image_paths, labels)
    grid = draw_grid({path.name: path for path in image_paths}, predictions, args.out)
    args.out.with_suffix(".json").write_text(json.dumps(predictions, indent=2))
    print(f"Wrote {grid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
