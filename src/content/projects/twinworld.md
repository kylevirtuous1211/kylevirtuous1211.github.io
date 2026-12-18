---
title: ECCV 2026 TwinWorld Challenge
emoji: 🏛️
cardTitle: 3D city from drone photos
badge: 🏅 4th, ECCV 2026 TwinWorld
period: September 2026
role: "Solo entrant."
order: 3
xyz:
  - "I placed 4th (Honorable Mention, final score 1.53) in the ECCV 2026 TwinWorld Challenge, rebuilding each 3D city block from only 12 to 24 drone photos, by building the whole pipeline from photos to rendered views and labeled 3D points."
  - "I raised the F-score against the laser scan from 0.49 to 0.58 and 3D mIoU from 0.12 to 0.34 over my entry built on the released sparse point cloud, while PSNR dipped from 20.42 to 19.95 dB, by seeding three families of 2D Gaussians with a dense multi-view-stereo point cloud and adding the labeled grid below."
  - "I raised my leaderboard semantic score by 0.06, by replacing my labeled surface points with a body-centered cubic grid of similar point count that reaches more ground truth within 10 cm, a metric-tuned change I disclosed to the organizers."
thumbnail: ../../assets/twinworld/renders.png
thumbnailAlt: Drone photos of three city scenes above my renders of the same views.
thumbnailFit: contain
figures:
  - image: ../../assets/twinworld/pipeline.png
    alt: >-
      Pipeline in five columns: the released capture, a dense MVS seed, three separately trained
      2DGS families (geometry, Gold Coast, rendering), fusion, and the final entry of 13 point clouds and 39 images.
    caption: "One dense point cloud seeds three separately trained families of 2D Gaussians."
    provenance: original
demos:
  - kind: image
    image: ../../assets/twinworld/renders.png
    alt: Three aerial scenes; the top row is the released reference photo, the bottom row my render of the same view.
    caption: "Held-out views: reference on top, my render below (mean of three seeds)."
  - kind: image
    image: ../../assets/twinworld/semantic.png
    alt: >-
      Top view of a U-shaped building: ground-truth labels, my labels transferred the way the metric
      transfers them, and a heat map of how much of the truth has a prediction within 10 cm.
    caption: "Labeled top view of one Gold Coast scene, with ground truth within 10 cm of a prediction as a heat map."
resultImages:
  - image: ../../assets/twinworld/leaderboard.png
    alt: Final-phase leaderboard; kylechen1211 is in fourth place with a final score of 1.53.
    caption: "Final-phase leaderboard: kylechen1211 (me) is 4th with a final score of 1.53."
  - image: ../../assets/twinworld/certificate.png
    alt: >-
      A dark navy ECCV 2026 workshop certificate awarding an Honorable Mention in the TwinWorld Challenge to kylechen1211 for Large-Scale 3D Semantic Gaussian Splatting Reconstruction, with two sponsor logos and the organizer's signature blurred.
    caption: "Honorable Mention certificate from the ECCV 2026 TwinWorld workshop."
  - image: ../../assets/twinworld/sweep.png
    alt: Scatter plot of pooled mIoU falling as the covering radius grows from 10 to 18 cm; the lattice in the final entry is circled near the top left.
    caption: "Semantic score against the grid's covering radius from 10 to 18 cm, with my final grid circled."
  - image: ../../assets/twinworld/volume.png
    alt: >-
      Two vertical slices of the same scene side by side: on the left, titled labeled surface, a thin L-shaped line of points with a 1 m scale bar; on the right, titled labeled BCC volume, a regular grid of points filling a band around the same L shape.
    caption: "Slice of one scene: an earlier labeled surface (left) and my final labeled grid (right)."
links:
  - label: Code on GitHub
    href: https://github.com/kylevirtuous1211/ECCV-TwinWorld-challenge
  - label: Factsheet (PDF, 9 pages)
    href: /files/twinworld-factsheet.pdf
---
