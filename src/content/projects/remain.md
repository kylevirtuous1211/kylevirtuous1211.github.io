---
title: 'REMAIN: Remembering Past the Context'
emoji: 🧠
cardTitle: Memory for streaming video
badge: 🔬 Research project, 2026
period: Fall 2026
role: "Lead researcher, first author."
order: 1
xyz:
  - "On TeleEgo questions asked again 300 s later, once their evidence has left the 256 s window, I raised accuracy from 44.8% with FluxMem's window alone to 53.9%, by storing 6 frames and the speech lines of each past clip."
  - "I showed the gain carries over to a second dataset, EgoLifeQA, at 7.2 points over the window alone, by keeping every TeleEgo setting unchanged and choosing the comparisons before the runs."
  - "I cut GPU time for the memory write step alone, window encoding excluded, by 84 to 94% versus captioning every clip as MERIT (ECCV 2026 oral) does, by indexing each past clip with frozen image and text encoders instead of captioning it."
thumbnail: ../../assets/remain/pipeline.png
thumbnailAlt: Two-panel method diagram with blurred video frames, on the left a film strip feeding a memory index, on the right a question pulling past clips and a live window into one answer.
thumbnailFit: contain
figures:
  - image: ../../assets/remain/pipeline.png
    alt: >-
      Method diagram in two panels, with every dataset video frame blurred. Panel (a), Cheap write: a film strip of egocentric video frames runs down the left.
      The newest clips go into a Streaming window box covering the last 256 seconds, drawn as a row of tokens where the oldest are pruned and merged,
      the middle pruned, and the newest kept. Clips leaving the window go through pruning-coupled selection into a Long-term memory box labeled
      caption-free index. For each past clip it keeps 6 frames, encoded by a SigLIP 2 image encoder, and its speech lines, encoded by a Qwen3-Embedding-4B
      text encoder. Panel (b), On-demand read: a person asks which food another diner called a must-eat about an hour ago. Clip-to-frame retrieval has two boxes.
      Rank past clips mixes a speech score (best line) and a frame score (best frame) with a weight, and keeps the top 9 clips.
      Top 2 frames per clip then picks the frames that best match the question. A Joint read box passes the streaming window plus the retrieved frames
      and speech lines to one Qwen2.5-VL-7B call, and a robot gives the correct answer, marked with a check.
    caption: "A past clip is stored as 6 frames and its speech lines, and read only when a question arrives."
    provenance: original
resultImages:
  - image: ../../assets/remain/accuracy-vs-write.png
    alt: >-
      Scatter plot of accuracy outside the context window (vertical axis, percent) against total write cost (horizontal axis, GPU seconds per video hour,
      log scale). REMAIN, labeled Ours, sits at the top left at about 54 percent, with a write cost close to FluxMem's. FluxMem is at about 45 percent,
      MERIT setup and HERMES at about 49 and 46 percent and over twice as costly, and OASIS at about 28 percent and the costliest, near 3,000.
      SimpleStream, which writes no memory, is in a separate strip at about 40 percent.
    caption: "TeleEgo accuracy 300 s later against total GPU time to write memory per video hour, window encoding included (log scale)."
links:
  - label: Paper on arXiv
    href: https://arxiv.org/abs/2612.05562
  - label: TeleEgo benchmark paper
    href: https://arxiv.org/abs/2510.23981
  - label: EgoLife benchmark paper
    href: https://arxiv.org/abs/2503.03803
---
