---
title: ECCV 2026 TwinWorld Challenge
emoji: 🏛️
cardTitle: 3D city from drone photos
badge: 🏅 4th at ECCV 2026 Challenge
period: Summer 2026
role: 'Solo entry. I did every step: drone photos in, rendered views and labeled 3D points out.'
order: 2
thumbnail: ../../assets/twinworld/renders.png
thumbnailAlt: Drone photos of three city scenes above my renders of the same views.
thumbnailFit: contain
problem: >-
  TwinWorld is a challenge at ECCV, a major computer vision conference.
  The task is to rebuild a city block in 3D from 12 to 24 drone photos with known camera poses (position and direction).
  The benchmark scores three things at once: new views rendered from held-out angles,
  a point cloud measured against a laser scan, and a semantic label on every point.
figures:
  - image: ../../assets/twinworld/pipeline.png
    alt: >-
      Pipeline in five columns: the released capture, a dense MVS seed, three separately trained
      2DGS families (geometry, Gold Coast, rendering), fusion, and the submission of 13 point clouds and 39 images.
    caption: >-
      From left to right, one dense point cloud (the seed) feeds three separately trained families of 2D Gaussians.
      A 2D Gaussian is a small flat disc of color, and many of them together form the scene.
      Each blue number is a gain I measured on the scenes with released ground truth before adopting the change.
    provenance: original
demos:
  - kind: image
    image: ../../assets/twinworld/renders.png
    alt: Three aerial scenes; the top row is the released reference photo, the bottom row my render of the same view.
    caption: >-
      Held-out views. Top row: the released reference. Bottom row: my render, the mean of three seeds.
      Each frame is that scene's median by PSNR.
  - kind: image
    image: ../../assets/twinworld/semantic.png
    alt: >-
      Top view of a U-shaped building: ground-truth labels, my labels transferred the way the metric
      transfers them, and a heat map of how much of the truth has a prediction within 10 cm.
    caption: >-
      Top view of one Gold Coast scene with semantic labels.
      The heat map shows how much of the ground truth has one of my predicted points within 10 cm,
      and only 36.3% of it does.
hardParts:
  - title: A depth bug in the rendering library
    body: >-
      gsplat, the open-source Gaussian splatting library I used, reports each disc's center depth for every pixel the disc covers when it renders 2D Gaussians.
      This is a known upstream issue that is still open.
      I recovered the point where each pixel's ray actually meets the disc from outputs the library already returns, with no retraining.
  - title: Rebuilding the seed when the input looked cropped
    body: >-
      The released sparse reconstruction covered a tiny share of image pixels and looked cropped from a larger model, so Gaussians grown from it left holes.
      I re-triangulated the images with poses fixed and seeded every model with a dense point cloud from multi-view stereo (MVS).
  - title: Same command, different result
    body: >-
      Two runs with the same command, seed and GPU ended with different Gaussian counts, because gsplat's backward pass sums with atomicAdd.
      Many GPU threads add into the same numbers in whatever order they finish, and floating-point rounding depends on that order.
      I treated runs with different seeds as an ensemble, keeping geometry points that other runs agreed on and averaging renders per pixel.
  - title: A semantic metric that ignores extra points
    body: >-
      The semantic term charges every ground-truth point with no prediction within 10 cm but ignores extra points.
      For the two test scenes without ground truth, I submitted a labeled covering lattice, a regular grid of labeled points filling the space around the surface.
      That is tuned to the metric without improving the reconstruction, so I disclosed it with a proposed fix.
  - title: Reimplementing the three official metrics
    body: >-
      Leaderboard submissions were limited.
      I reimplemented the three official metrics from their written definitions and checked them against the board's printed scores.
      They matched on every development-phase upload I compared.
      A validator also checks each archive against the organizers' dummy submission before upload.
results:
  - label: Final placing
    value: 4th
    note: Honorable Mention; final score 1.53
  - label: Rendering
    value: 19.95 dB
    note: PSNR, how close my renders are to the reference photos
  - label: Geometry
    value: '0.58'
    note: F-score, how well my point cloud matches the laser scan
  - label: Semantics
    value: '0.34'
    note: 3D mIoU over five classes, how well my labels overlap the truth
resultImages:
  - image: ../../assets/twinworld/leaderboard.png
    alt: Final-phase leaderboard; kylechen1211 is in fourth place with a final score of 1.53.
    caption: The final-phase leaderboard. kylechen1211 is me.
  - image: ../../assets/twinworld/certificate.png
    alt: >-
      A dark navy ECCV 2026 workshop certificate awarding an Honorable Mention in the TwinWorld Challenge to kylechen1211 for Large-Scale 3D Semantic Gaussian Splatting Reconstruction, with two sponsor logos and the organizer's signature blurred.
    caption: >-
      The Honorable Mention certificate from the ECCV 2026 TwinWorld workshop.
      It says the award recognizes insightful contribution and valuable feedback that helps shape the next iteration of the challenge.
  - image: ../../assets/twinworld/sweep.png
    alt: Scatter plot of pooled mIoU falling as the covering radius grows from 10 to 18 cm; the submitted lattice is circled near the top left.
    caption: >-
      The semantic score falls as the covering radius grows from 10 to 18 cm, and shell thickness barely matters.
      The circled point near the top left is the submitted lattice, the best one that fits the point budget.
  - image: ../../assets/twinworld/volume.png
    alt: Two top-view point plots of the same corner, a thin labeled surface on the left and a filled lattice volume on the right.
    caption: >-
      Left, a labeled surface; right, a labeled lattice volume with almost the same number of points.
      The volume fills the neighborhood around the surface instead of covering the surface alone.
links:
  - label: Code on GitHub
    href: https://github.com/kylevirtuous1211/ECCV-TwinWorld-challenge
  - label: Factsheet (PDF, 9 pages)
    href: /files/twinworld-factsheet.pdf
---
