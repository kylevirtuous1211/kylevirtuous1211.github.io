---
title: 'AAAI 2025 NSF HDR Hackathon: Hybrid Butterflies'
emoji: 🦋
cardTitle: Spotting hybrid butterflies
badge: 🥈 2nd overall, AAAI Hackathon
period: January 2025
role: "Main developer, butterfly track."
order: 7
xyz:
  - "I helped my team of 6 place 2nd overall across the three challenges of the AAAI 2025 NSF HDR Hackathon (8th on the hybrid butterfly challenge leaderboard), by building the model that scores whether a butterfly photo shows a hybrid, a cross-bred butterfly."
  - "I chose calibrated SGD on frozen DINOv2-base features of pinned Heliconius wing photos as the final classifier, by comparing it with SVM and kNN at the threshold where 95% of non-hybrids are still called non-hybrid, because its scores track how often a photo is a hybrid."
thumbnail: ../../assets/butterfly/predictions.png
thumbnailAlt: Six photos of pinned Heliconius wings on gray card, each with the model's hybrid probability above it.
figures:
  - image: ../../assets/diagrams/butterfly.png
    alt: >-
      Four numbered steps that each photo takes, in training and in the final entry.
      1, Preprocess: a photo of pinned wings on gray card, drawn as simple shapes, is resized to a square.
      In training, its background turns white.
      2, DINOv2, frozen: the square photo is cut into patches.
      DINOv2, drawn as a funnel with a snowflake for its frozen weights, turns the photo into tokens.
      3, Embedding: the CLS token is joined with the mean of the patch tokens into one vector.
      4, Linear classifier: a straight line splits hybrids from non-hybrids.
      A dial shows the calibrated hybrid probability.
      Marked as Kyle's design decisions: the white background in training; the frozen backbone, chosen over BioCLIP;
      the global token kept with local detail; and the classifiers compared at the operating point, a tick on the dial.
    caption: "A frozen DINOv2 turns each photo into one vector, and a linear classifier gives the hybrid probability."
    provenance: redrawn
demos:
  - kind: image
    image: ../../assets/butterfly/predictions.png
    alt: >-
      Top row: three hybrids with hybrid probabilities 0.67, 0.45, and 0.63. Bottom row: three non-hybrids from the
      hybrids' parent subspecies with probabilities 0.02, 0.01, and 0.28.
    caption: "Hybrid probability on six training photos: three hybrids on top, three non-hybrids below."
resultImages:
  - image: ../../assets/butterfly/award.webp
    alt: >-
      Kyle, in a white shirt and a lanyard, receives a Second Place certificate from a man in a red plaid shirt in a hotel conference room, the winners slide projected behind them.
    caption: "Second Place certificate, AAAI 2025 NSF HDR Hackathon."
links:
  - label: Code on GitHub
    href: https://github.com/kylevirtuous1211/Hackathon-Butterfly-Hybrid-Detection
  - label: Challenge on Codabench
    href: https://www.codabench.org/competitions/3764/
---
