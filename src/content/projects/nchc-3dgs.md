---
title: 'NCHC 3D Gaussian Splatting: Find Objects by Name'
emoji: 🔎
cardTitle: Find objects in 3D by name
badge: 🔬 NCHC research, 2026
period: July 2026 to present
role: "Research intern, now part-time researcher."
order: 4
xyz:
  - "I implemented EG-PairGS, which splits a 3D Gaussian splatting scene into text-searchable objects with no extra training, lifting my PairGS rebuild from 47.6 to 60.8 mean mIoU at top-3 on LERF-OVS (PairGS reports 60.4), by adding the evidence gate and the query floor."
  - "I designed the evidence gate, which alone lifted my rebuild from 47.6 to 58.1 mean mIoU at top-3 on LERF-OVS, by dropping an edge between two Gaussians unless at least 2.5 effective views back it."
  - "I built a browser viewer where one click selects a Gaussian cluster at any of levels 9 to 13, from a whole vase to a single flower head, by sorting Spark's unsorted raycast hits, lowering its opacity cutoff and letting nearby Gaussians vote."
thumbnail: ../../assets/nchc-3dgs/garden-sam-card.png
thumbnailAlt: >-
  One view of a round garden table with a vase on it, cut into three slices: the photo, the same view split into
  whole objects by SAM, and split again into parts.
teaser:
  src: /media/nchc-3dgs/garden-demo.mp4
  poster: ../../../public/media/nchc-3dgs/garden-demo.jpg
  caption: "My viewer on the public Mip-NeRF 360 garden scene: a click selects a cluster, from level 9 to 13."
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
    caption: "EG-PairGS pipeline, with my three additions in orange: evidence gate, part-level cascade and query floor."
    provenance: original
demos: []
resultImages:
  - image: ../../assets/nchc-3dgs/lerf-ovs-results.png
    alt: >-
      A grid of four LERF-OVS scenes: ramen, teatime, figurines, and waldo kitchen. For each, the rendered scene, colored clusters at two levels,
      and three text queries such as "egg", "stuffed bear", and "toaster" highlighted on a gray copy of the scene.
    caption: "EG-PairGS on the four LERF-OVS scenes: render, level 9 and 13 clusters, three text queries."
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
