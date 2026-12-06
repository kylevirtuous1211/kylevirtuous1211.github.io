---
title: 'NCHC 3D Gaussian Splatting: Find Objects by Name'
emoji: 🔎
cardTitle: Find objects in 3D by name
badge: 🔬 NCHC research · 2026
period: July 2026 to present
role: Researcher. I implemented EG-PairGS.
order: 4
thumbnail: ../../assets/nchc-3dgs/garden-sam-card.png
thumbnailAlt: >-
  One view of a round garden table with a vase on it, cut into three slices: the photo, the same view split into
  whole objects by SAM, and split again into parts.
problem: >-
  A 3D Gaussian splatting scene is hundreds of thousands to over a million fuzzy blobs, and none of them knows which
  object it belongs to.
  Open-vocabulary segmentation groups them into objects you can find by typing a name or clicking one.
  PairGS does it with no training, but its paper ships no code.
teaser:
  src: /media/nchc-3dgs/garden-demo.mp4
  poster: ../../../public/media/nchc-3dgs/garden-demo.jpg
  caption: >-
    My EG-PairGS viewer on the public Mip-NeRF 360 garden scene, recorded live and edited for length:
    a click selects the cluster at the slider's level, from a whole vase at level 9 to a single flower head at level 13.
figures:
  - image: ../../assets/nchc-3dgs/egpairgs.png
    alt: >-
      EG-PairGS pipeline in four steps, drawn on the public Mip-NeRF 360 garden scene.
      Scene and 2D priors: a view of the round garden table with a vase on it, shown as the photo, its whole-level SAM
      masks and its part-level SAM masks; each mask gets one CLIP embedding; the trained scene has 185 capture views.
      Pair affinity: two Gaussians i and j on the table mask joined by an edge whose affinity is the share of their
      per-view weight that lands on the same mask, a thinner edge from j to a Gaussian on the vase, candidate pairs
      taken from each Gaussian's 10 nearest neighbors in a 9D descriptor, and an evidence gate that zeroes an edge
      with under 2.5 effective views.
      Hierarchy: TreeDBSCAN clusters at levels 0, 9 and 13 as colorings of the scene, and a tree in which levels 0 to 9
      nest and a granularity cascade re-cuts them with part masks into levels 10 to 13.
      Query: the text "table" goes through CLIP and is scored against each cluster's CLIP feature, a query floor bars
      clusters under 100 Gaussians, and the answer shows the table in color with the rest of the scene gray.
      Orange marks my three changes.
    caption: >-
      PairGS takes the 2D masks that SAM (a model that cuts a photo into object regions) draws in each view and projects
      them onto the Gaussians.
      It scores how consistently each nearby pair lands on the same mask across views, clusters that graph into nested
      levels, and answers a text query with whole clusters.
      Orange marks my three additions.
      The evidence gate drops an edge that has too few views behind it.
      The part-level cascade re-cuts the clusters into finer levels with part masks.
      The query floor bars a cluster under 100 Gaussians from answering, since in the waldo kitchen scene a cluster of 19
      had won "sink" and drawn no pixels.
      The pictures are from my garden run, which used the cascade but not the gate;
      everything drawn over or around them is schematic.
    provenance: original
demos:
  - kind: image
    image: ../../assets/nchc-3dgs/lerf-ovs-results.png
    alt: >-
      A grid of four LERF-OVS scenes: ramen, teatime, figurines, and waldo kitchen. For each, the rendered scene, colored clusters at two levels,
      and three text queries such as "egg", "stuffed bear", and "toaster" highlighted on a gray copy of the scene.
    caption: >-
      EG-PairGS on the four public LERF-OVS scenes, a benchmark where you query a scene by text.
      Left to right: the rendered scene, clusters at level 9 from whole-level masks,
      clusters at level 13 from the part-level cascade, and three text queries.
      Every level nests in the one above.
hardParts:
  - title: Recompute what the stock rasterizer hides
    body: >-
      In my reading, PairGS weighs each view of a pair by both Gaussians' peak blending weights, which no stock 3DGS rasterizer returns.
      I redid the compositing (how overlapping Gaussians blend into a pixel) in pure PyTorch to get those weights.
      My PyTorch render matches the CUDA rasterizer's almost exactly, at 69 to 73 dB PSNR (higher means closer to identical).
  - title: Count the views behind an edge
    body: >-
      PairGS rates an edge by a ratio, so it scores as high when one view agrees on it as when hundreds do.
      My evidence gate, which requires 2.5 or more effective views per edge, lifted my rebuild from 47.6 to 58.1 at top-3 on LERF-OVS.
  - title: Keep the coarse levels as they were
    body: >-
      My part-level cascade only re-cuts the whole-level clusters with part masks, so levels 0 to 9 come out bit for bit as they were.
      Two other methods, GARField and THGS, also build multi-scale hierarchies whose levels nest, so the cascade is not a new idea.
      What differs is narrow: in THGS's bottom-up merge the coarse grouping depends on the fine one, and GARField learns every scale in one field.
  - title: Give "invisible" a number
    body: >-
      Read literally, PairGS counts any contribution as visible, so buried Gaussians voted for the mask of whatever hid them.
      My default calls a Gaussian invisible below a peak blending weight of 1/255, where it cannot change a pixel by one 8-bit level.
  - title: Click the splat you meant
    body: >-
      My browser viewer renders with Spark, whose raycast silently returns hits unsorted, skips faint splats, and lands each hit in front of a splat's center.
      The viewer sorts hits with three.js's raycaster, lowers the opacity cutoff, and lets nearby Gaussians vote.
results:
  - label: My rebuild of PairGS → with my 2 fixes
    value: 47.6 → 60.8
    note: LERF-OVS mean mIoU at top-3; PairGS reports 60.4
  - label: The part-level cascade
    value: −5.2 to +12.7
    note: LERF-OVS mean mIoU change, depending on the readout
  - label: Pure-PyTorch compositing
    value: 69 to 73 dB
    note: PSNR of my PyTorch render against the CUDA rasterizer
links:
  - label: PairGS paper
    href: https://arxiv.org/abs/2607.01140
  - label: LERF scenes
    href: https://www.lerf.io/
  - label: GARField paper
    href: https://arxiv.org/abs/2401.09419
  - label: THGS paper
    href: https://arxiv.org/abs/2504.13153
---
