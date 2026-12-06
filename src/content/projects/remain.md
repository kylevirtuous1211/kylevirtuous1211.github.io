---
title: 'REMAIN: Remembering Past the Context'
emoji: 🧠
cardTitle: Questions about past video
badge: 📄 First-author paper · 2026
period: Fall 2026
role: First author. I designed the method and the evaluation, ran every experiment myself, and wrote the paper.
order: 1
thumbnail: ../../assets/remain/pipeline.png
thumbnailAlt: Two-panel method diagram with blurred video frames, on the left a film strip feeding a memory index, on the right a question pulling past clips and a live window into one answer.
thumbnailFit: contain
problem: >-
  A person using a robot or smart glasses with an always-on camera can ask about something that happened hours ago.
  Models that stream video drop or compress the distant past.
  Models with a long-term memory first write a text caption for every clip, which is expensive.
  My method stores a few frames and the speech lines of each clip and looks them up only when a question arrives.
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
    caption: >-
      I blurred the dataset's video frames.
      Left panel: writing to memory is cheap because a past clip is stored as 6 frames and its speech lines, with no caption.
      Right panel: memory is read only when a question arrives; I retrieve the best past clips by speech and frames and answer from them together with the live window.
    provenance: original
hardParts:
  - title: Ask every question twice
    body: >-
      A memory test that asks each question only once cannot tell forgetting from never knowing.
      The window is the recent video the model sees directly, the last 256 seconds in my method.
      I designed the evaluation so each test question is asked once with the evidence in the window and again after it has left, at fixed delays, and I compare the two.
  - title: Store the past without writing captions
    body: >-
      Captioning every clip makes writing cost a generative model call per clip.
      I designed the memory to keep a few frames and the speech lines under frozen-encoder keys, so apart from speech recognition no model generates anything while writing.
  - title: Use a second dataset without retuning
    body: >-
      TeleEgo and EgoLifeQA are two datasets of long first-person videos, each with questions about what happened in them.
      Tuning again on EgoLifeQA could have inflated the score.
      I carried every setting over from TeleEgo and chose the comparisons before the runs.
      The gain over using the window alone then shows whether the method works on data it was not tuned on.
  - title: What the cost numbers count
    body: >-
      Speech recognition runs for every method, so I left it out of every write cost on this page and said so beside the number.
      The 84 to 94% saving leaves out encoding the window as well, and the scatter plot below counts that step.
      I also reported the savings with the shared steps counted on both sides, and those are much smaller.
results:
  - label: Evidence outside the window
    value: +9.1 points
    note: TeleEgo, asked again 300 s later; 53.9% vs 44.8% with the window alone
  - label: A second dataset
    value: +7.2 points
    note: EgoLifeQA, gain over the window alone, every setting carried over from TeleEgo
  - label: Less GPU time to write
    value: 84 to 94%
    note: long-term memory write step only, vs captioning every clip; speech recognition not counted
resultImages:
  - image: ../../assets/remain/accuracy-vs-write.png
    alt: >-
      Scatter plot of accuracy outside the context window (vertical axis, percent) against total write cost (horizontal axis, GPU seconds per video hour,
      log scale). REMAIN, labeled Ours, sits at the top left at about 54 percent, with a write cost close to FluxMem's. FluxMem is at about 45 percent,
      MERIT setup and HERMES at about 49 and 46 percent and over twice as costly, and OASIS at about 28 percent and the costliest, near 3,000.
      SimpleStream, which writes no memory, is in a separate strip at about 40 percent.
    caption: >-
      Up and to the left is better.
      The vertical axis is accuracy on TeleEgo questions asked again 300 seconds later, after the evidence has left the window.
      The horizontal axis is GPU time spent writing memory per hour of video, including encoding the window, on a log scale.
      REMAIN (labeled Ours) is the only point that is both highest and among the cheapest to write; the other points are the methods I compared against.
links:
  - label: Paper on arXiv
    href: https://arxiv.org/abs/2612.05562
  - label: TeleEgo benchmark paper
    href: https://arxiv.org/abs/2510.23981
  - label: EgoLife benchmark paper
    href: https://arxiv.org/abs/2503.03803
---
