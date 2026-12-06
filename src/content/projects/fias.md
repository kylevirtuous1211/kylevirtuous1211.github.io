---
title: 'FIAS: Explainable Fitness Form Feedback'
emoji: 🏋️
cardTitle: Webcam exercise form coach
badge: 🏅 NTHU CS · Honorable Mention
period: March 2025 to January 2026
role: Core developer on a team of 3; for an NTHU undergraduate project, I built the training and cross-view study, Grad-CAM, the LLM coach, and the demos.
order: 8
thumbnail: ../../assets/fias/gradcam.jpg
thumbnailAlt: Kyle mid push-up on green turf, seen from the side, with the model's joint skeleton drawn over him in warm and cool colors.
problem: >-
  A webcam watches someone exercise, and the model names the exercise and checks the form from joint positions alone.
  After a set, Grad-CAM marks the joints the model relied on, and an LLM turns that into coaching.
  A model trained on one camera side did poorly on the other.
figures:
  - image: ../../assets/diagrams/fias.png
    alt: >-
      Four numbered steps in two phases. Live, from the webcam: 1, RTMPose, drawn as a push-up with its joints found,
      finds the joints in each frame; 2, ST-GCN++, drawn as a stack of skeletons over time, labels exercise and form, or idle.
      After a set, on the saved recording: 3, Grad-CAM, a photo of Kyle mid push-up with the joints colored from less to more weight,
      shows the joints the model relied on; 4, an LLM coach, a robot whose reply, shortened from the team report's example,
      says to keep your elbows directly in line with your shoulders, gives advice a person can read.
      Marked as Kyle's design decisions: both camera sides in training, the idle class, explaining afterward, and turning the joint map into words.
    caption: >-
      The live phase only labels the exercise and form, which keeps it real-time; I run Grad-CAM and the LLM coach on the recording after a set, so each set ends with a report.
    provenance: redrawn
demos: []
hardParts:
  - title: Both camera sides in one training set
    body: >-
      A model trained on 2D joint positions from one camera side scored only about 24 to 38% on the other side.
      I then trained on front and back clips together, and the live demo loads a model that learned from both.
  - title: Recognize live, explain afterward
    body: >-
      The webcam path only labels the exercise and form: it averages the last 5 predictions and shows Idle unless the top score is over 0.5.
      Grad-CAM and the LLM run on the saved recording when the user presses a button.
  - title: From a joint map to words a coach would say
    body: >-
      Grad-CAM shows which joints the model relied on, but that does not tell the user what they did wrong.
      I turned it into a per-second timeline of the best action and top joints.
      The prompt bans words like model, frame, and json so the reply reads like a coach.
  - title: An idle class, so a sip of water gets no coaching
    body: >-
      The model learns an idle class from up to 200 QEVD dataset clips of everyday activity, such as grabbing a towel or drinking from a bottle.
      If a whole recording comes back idle, my prompt has the coach ask for bigger, clearer movements instead of critiquing form.
  - title: A loss that cares which exercise it is
    body: >-
      The coach's advice only makes sense if the exercise is right, and early runs sometimes predicted the wrong one.
      I added a hierarchical loss that penalizes a wrong exercise more than a wrong form of the right exercise.
results:
  - label: Trained on both sides
    value: '96.49%'
    note: best 2D model; own dataset, per-clip split, small test set
  - label: Trained on one side
    value: 24 to 38%
    note: 2D, tested on the other side; own dataset, per-clip split, small test set
  - label: Best 3D-lifted model
    value: '81.87%'
    note: both sides; own dataset, per-clip split, small test set
links:
  - label: Code on GitHub
    href: https://github.com/kylevirtuous1211/FIAS-A-Framework-for-Explainable-Skeleton-based-Action-Recognition-to-Empower-LLM-Fitness-Coaches
---
