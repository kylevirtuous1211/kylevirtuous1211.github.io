# Reproductions

Two scripts that rerun Kyle's hackathon models from their own repos and turn the result into a demo for the site, and one that renders a figure of Kyle's paper for it.
They need PyTorch and friends, which are not site dependencies, so they run in a throwaway uv environment layered over the `tools/` project.
Never add these packages to `tools/pyproject.toml`.

```sh
REPRO_ENV="--with torch --with transformers --with scikit-learn==1.3.2 --with joblib"
```

Both scripts write into `tools/.cache/repro/` (gitignored); `tools/assets/manifest.toml` imports the outputs from there, and the imported files are committed.
Downloads (GeoLife, challenge photos) belong in their own empty directory outside the repo.
CPU-only PyTorch is enough for both.

## Meichu: `meichu_replay.py`

```sh
uv run --directory tools $REPRO_ENV python -I repro/meichu_replay.py \
  --repo <Meichu checkout at d3d6640> --geolife <extracted "Geolife Trajectories 1.3"> \
  --user 001 --trajectories 3 --out .cache/repro/meichu --work <scratch dir>
```

- GeoLife comes from Microsoft Research's public download (`Geolife Trajectories 1.3.zip`, 313 MB).
- The checkout has no `scaler.gz` (its `data/` is gitignored), so the script first runs the repo's own `preprocess_geolife_data` over all 18,670 GeoLife trajectories, which refits the same scaler on every delta (a few minutes).
- The threshold is the repo's `calculate_threshold_percentile` at its default percentile (99.9) over the train split from the repo's `get_dataloaders` (seed 42, 80/10/10): 19,200,254 windows, the same count as `model/lstm.log`.
  (`calculate_threshold_percentile` defaults to 99.9; the repo's `find_anomaly_threshold()` wrapper around it defaults to 90.)
  One CPU pass takes about 20 minutes and is cached in the work directory.
  The repo's loaders use worker processes, which cannot re-import the aliased repo package on Windows, so the script reads the same train split in-process.
  File order from `glob` differs between Windows and the original Linux machine, so the split holds different windows than in training; the percentile of an 80% random sample barely moves.
- Trajectories: user 001's trips of 300 to 3,000 points, the three with the most points above the threshold (or `--ids`, which must name trips that exist for that user; unknown names stop the run before the threshold pass).
- Output: `meichu-replay.mp4` (frames encoded with `sitetools.assets.transcode_video`), the last frame as PNG, and `meichu-replay.json` with the threshold and the picks.

Last run (2026-11-11):

| | |
| --- | --- |
| Threshold (99.9th percentile, train split) | 1.171640 |
| Repo's committed `threshold_percentile_e23_99_9.txt` | 1.1905488 (1.6% higher; see the split note above) |
| Trip `20081102030834` | 1,943 points, 97 above the threshold, max error 13.87 (a GPS jump near the start) |
| Trip `20081029234123` | 1,988 points, 51 above, max error 1.249 |
| Trip `20081119104736` | 1,779 points, 50 above, max error 1.731 |
| Video | 15 s, 0.18 MB, 1280x720 at 24 fps |

## Butterfly: `butterfly_predict.py`

```sh
uv run --directory tools $REPRO_ENV python -I repro/butterfly_predict.py \
  --repo <Butterfly checkout at 888048c> --images <dir of 6 photos> \
  --labels <butterfly_anomaly_train.csv> --out .cache/repro/butterfly/butterfly-predictions.png
```

- The photos and `butterfly_anomaly_train.csv` come from the Google Drive folder linked in the repo's README (`both`).
  The folder page lists only its first 50 files (all non-hybrids), so the hybrids were found by name and downloaded by file id.
  The photos are also public on Zenodo (Cambridge butterfly wing collection, CC BY 4.0).
- The six photos: hybrids `CAM016790`, `CAM017821`, `CAM018524` and non-hybrids from their parent subspecies (8 and 9) `CAM011430`, `CAM011441`, `CAM018291`, all on grey card.
  The first pick of non-hybrids (`15N016`, `18N0602`, `19N0004`) was dropped because two were shot on a green board while the hybrids are on grey card; with every photo on grey card, the background is not an obvious cue in the grid.
  (All 91 hybrids in this CSV are `CAM` photos from three Zenodo records; that says nothing about the team's own training split, which was larger.)
- The model is `submission/submission_DINO_svm/model.py`, called as Codabench calls it.
- `torchvision` is not an approved dependency, and `model.py` uses it only for `Resize((224, 224))`, `ToTensor()`, and `Normalize(mean, std)` on a PIL image.
  The script hands `model.py` a stand-in that does exactly those three steps the way torchvision does them for PIL input.
  Its run gave the same `butterfly-predictions.json`, to the last float digit, as the earlier run with real torchvision installed.
- `clf.pkl` is unpickled through an allow-list of the exact nine scikit-learn and NumPy globals a `pickletools` audit found in it.
  Every other global is refused; this narrows what a pickle can reach but is not a security boundary for an untrusted file.
- `facebook/dinov2-base` downloads from the Hugging Face Hub on first use.

Last run (2026-11-11):

| Photo | Label | P(hybrid) |
| --- | --- | --- |
| CAM016790 | hybrid | 0.6708 |
| CAM017821 | hybrid | 0.4542 |
| CAM018524 | hybrid | 0.6260 |
| CAM011430 | non-hybrid | 0.0223 |
| CAM011441 | non-hybrid | 0.0054 |
| CAM018291 | non-hybrid | 0.2785 |

Warnings seen, left visible on purpose:

- scikit-learn `InconsistentVersionWarning`: `clf.pkl` was pickled with scikit-learn 1.4.2, while the submission's `requirements.txt` (and this environment) pin 1.3.2.
  The run uses 1.3.2 because the submission's `requirements.txt` pins it; which version Codabench actually ran is not recorded.
  The probabilities above are what 1.3.2 gives.
- `huggingface_hub` warns that Windows without Developer Mode cannot use symlinks in its cache; harmless.

## Fallbacks

If a reproduction fails, the page falls back to existing results (Meichu: `plots/anomaly_heatmaps/*.png`; Butterfly: the redrawn diagram plus a results table), and the reason is written here.
Neither fallback was needed.

## REMAIN: `remain_figure.py`

```sh
uv run --directory tools python -I repro/remain_figure.py \
  --pdf ~/Downloads/remain-figures/remain-pipeline.pdf --out .cache/repro/remain --frames 35
```

- The PDF is the paper's method figure, copied from the paper's LaTeX source; it needs only the site's own dependencies.
- Its 35 video frames come from the TeleEgo benchmark (research use only, real people), so each is blurred to its exact bounds at full strength; the run stops if the figure holds a different number of frames.
- The asset manifest's `blur` boxes are not used here: they fade in over a ring at each box's edge, which left the frames' borders sharp.
