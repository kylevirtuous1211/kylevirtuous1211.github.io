---
title: 'FIAS: Explainable Fitness Form Feedback'
emoji: 🏋️
cardTitle: Webcam exercise form coach
badge: 🏅 NTHU CS Honorable Mention
period: March 2025 to January 2026
role: "Core developer, team of 3."
order: 8
xyz:
  - "I helped my team build a webcam coach that names the exercise and checks form from joint positions alone, reaching 96.49% accuracy over 9 exercise and form classes (best 2D model, own dataset, per-clip split, small test set) and about 10 FPS live on a GTX 1080 Ti, by building the model training pipeline."
  - "I raised accuracy on back-view clips to 81 to 85%, up from about 24 to 38% for a front-only model, with 100% on front-view clips (2D, same small test set), by training on front and back clips together, the model the live demo now uses."
  - "I made the advice readable, by feeding Grad-CAM through a per-second timeline of best action and top joints to an LLM coach whose prompt bans words like model and frame."
thumbnail: ../../assets/fias/gradcam.jpg
thumbnailAlt: Kyle mid push-up on green turf, seen from the side, with the model's joint skeleton drawn over him in warm and cool colors.
figures:
  - image: ../../assets/diagrams/fias.png
    alt: >-
      Four numbered steps in two phases. Live, from the webcam: 1, RTMPose, drawn as a push-up with its joints found,
      finds the joints in each frame; 2, ST-GCN++, drawn as a stack of skeletons over time, labels exercise and form, or idle.
      After a set, on the saved recording: 3, Grad-CAM, a photo of Kyle mid push-up with the joints colored from less to more weight,
      shows the joints the model relied on; 4, an LLM coach, a robot whose reply, shortened from the team report's example,
      says to keep your elbows directly in line with your shoulders, gives advice a person can read.
      Marked as Kyle's design decisions: both camera sides in training, the idle class, explaining afterward, and turning the joint map into words.
    caption: "Live phase labels exercise and form. Grad-CAM and the LLM coach run on the recording after a set."
    provenance: redrawn
demos: []
links:
  - label: Code on GitHub
    href: https://github.com/kylevirtuous1211/FIAS-A-Framework-for-Explainable-Skeleton-based-Action-Recognition-to-Empower-LLM-Fitness-Coaches
---
