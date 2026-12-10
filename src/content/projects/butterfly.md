---
title: '2025 AAAI NSF HDR Hackathon: Hybrid Butterflies'
emoji: 🦋
cardTitle: Spotting hybrid butterflies
badge: 🥈 2nd overall, AAAI Hackathon
period: January 2025
role: Main developer, with 2 teammates assisting.
order: 7
thumbnail: ../../assets/butterfly/predictions.png
thumbnailAlt: Six photos of pinned Heliconius wings on gray card, each with the model's hybrid probability above it.
problem: >-
  The task is to estimate the probability that a photo of a Heliconius butterfly's pinned wings shows a hybrid of two subspecies.
  Hybrids are rare and can look a lot like their parents.
  The model also has to run inside the organizers' Codabench harness (the competition's scoring platform), one image at a time.
figures:
  - image: ../../assets/diagrams/butterfly.png
    alt: >-
      Four numbered steps that each photo takes, in training and in the submission.
      1, Preprocess: a photo of pinned wings on gray card, drawn as simple shapes, is resized to a square.
      In training, its background turns white.
      2, DINOv2, frozen: the square photo is cut into patches.
      DINOv2, drawn as a funnel with a snowflake for its frozen weights, turns the photo into tokens.
      3, Embedding: the CLS token is joined with the mean of the patch tokens into one vector.
      4, Linear classifier: a straight line splits hybrids from non-hybrids.
      A dial shows the calibrated hybrid probability.
      Marked as Kyle's design decisions: the white background in training; the frozen backbone, chosen over BioCLIP;
      the global token kept with local detail; and the classifiers compared at the operating point, a tick on the dial.
    caption: >-
      In steps 2 and 3, a frozen DINOv2 image model turns each photo into one vector.
      In step 4, a small linear classifier gives the hybrid probability.
    provenance: redrawn
demos:
  - kind: image
    image: ../../assets/butterfly/predictions.png
    alt: >-
      Top row: three hybrids with hybrid probabilities 0.67, 0.45, and 0.63. Bottom row: three non-hybrids from the
      hybrids' parent subspecies with probabilities 0.02, 0.01, and 0.28.
    caption: >-
      Top row: three hybrids, scored 0.45 to 0.67. Bottom row: three non-hybrids from their parent subspecies, scored 0.01 to 0.28.
      Every hybrid ranks above every non-hybrid, even the one at 0.45 that a 0.5 cutoff would miss.
      All six were shot on gray card, so the background is not an obvious cue.
      The scores come from a fresh run of the repo's submission code, on photos from the challenge's training data,
      so this shows the pipeline working, not its accuracy.
      Photos: Cambridge butterfly wing collection on Zenodo, CC BY 4.0.
hardParts:
  - title: Choosing the backbone
    body: >-
      BioCLIP, an image model built for biology, looked like the natural pick for butterflies, but DINOv2, a general-purpose image model, did better.
      I built the final model as a small classifier on a frozen DINOv2-base, whose weights stay fixed while the classifier trains.
      With only a few thousand labeled photos, that was far cheaper to iterate on than fine-tuning.
  - title: A global token and the local detail
    body: >-
      The CLS token is one vector that summarizes the whole image, and the patch tokens are one vector per small square of it.
      A hybrid can differ from its parents in a single band or spot.
      So I joined the CLS token with the mean of the patch tokens, to keep the summary and the local detail together.
  - title: Comparing three classifiers at one threshold
    body: >-
      I compared an SVM, calibrated SGD, and kNN at the threshold where 95% of non-hybrids are still called non-hybrid, and on local validation they were within a hair of each other.
      I submitted the calibrated SGD classifier, whose scores are calibrated probabilities that track how often a photo really is a hybrid.
results:
  - label: Final result
    value: Overall 2nd
    note: "across the three challenges of the AAAI 2025 NSF HDR Hackathon; 5th on this hybrid butterfly challenge's final leaderboard"
  - label: Hybrid recall
    value: '0.998'
    note: share of hybrids caught; local validation, kNN, at non-hybrid recall 0.95; submitted SGD was close
  - label: Hybrid precision
    value: '0.957'
    note: local validation, same split and threshold
  - label: AUC
    value: '0.975'
    note: local validation, same split; 1.0 would mean every hybrid ranks above every non-hybrid
resultImages:
  - image: ../../assets/butterfly/award.webp
    alt: >-
      Kyle, in a white shirt and a lanyard, receives a Second Place certificate from a man in a red plaid shirt in a hotel conference room, the winners slide projected behind them.
    caption: Receiving the Second Place certificate at the AAAI 2025 NSF HDR Hackathon, where my team placed 2nd overall across the three challenges.
links:
  - label: Code on GitHub
    href: https://github.com/kylevirtuous1211/Hackathon-Butterfly-Hybrid-Detection
  - label: Challenge on Codabench
    href: https://www.codabench.org/competitions/3764/
---
