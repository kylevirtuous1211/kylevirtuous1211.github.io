---
title: 'Meichu Hackathon 2025: Dementia Trajectory Anomalies'
emoji: 🧓
cardTitle: GPS alerts for dementia caregivers
badge: 🥇 Track 1st, Meichu Hackathon
period: Fall 2025
role: "Algorithm designer, team of 5."
order: 6
xyz:
  - "I helped my team win 1st place in the Maker Track at Meichu Hackathon 2025, by designing the algorithm that flags where a phone's GPS log stops looking like an ordinary trip, to warn caregivers of people with dementia."
  - "I made the alarm able to fire, by replacing a mean plus 3 standard deviations cutoff with a percentile, since the long error tail had pushed that cutoff to 668 against a mean error of 0.52 on the LSTM autoencoder I trained on 19.2 M 50-step windows from 182 GeoLife users."
  - "I turned a flicker of per-window alarms into one stretch for the caregiver to read, by requiring 10 windows in a row over the threshold and coloring each point by its worst window."
thumbnail: ../../../public/media/meichu/replay.jpg
thumbnailAlt: A GPS trace drawn point by point, most of it dark purple and one stretch glowing yellow where the model flags it.
figures:
  - image: ../../assets/diagrams/meichu.png
    alt: >-
      Four numbered steps.
      1, Step deltas: GeoLife trajectories, used in training, and a phone's GPS log, used once deployed, are prepared the same way.
      Each turns its GPS fixes into the steps from one fix to the next.
      2, LSTM autoencoder: an encoder and a decoder, joined only through a narrow middle, learn to rebuild ordinary trips.
      A dashed link over them, crossed out, stands for the attention variant.
      3, Reconstruction error: a histogram of window errors has a long tail, cut by a threshold line.
      A window rebuilt badly enough to pass the line counts as unusual.
      4, Events and heatmap: a walk on a map is colored from less to more error.
      It stays dark where the walk is ordinary and turns yellow on one boxed stretch, where it doubles back.
      Marked as Kyle's design decisions: steps instead of places, the plain autoencoder instead of attention,
      a percentile threshold instead of the mean plus 3 standard deviations, and one stretch for the caregiver to read.
    caption: "An autoencoder trained on ordinary movement flags 50-step GPS windows it rebuilds badly."
    provenance: redrawn
demos:
  - kind: video
    src: /media/meichu/replay.mp4
    poster: ../../../public/media/meichu/replay.jpg
    loop: true
    caption: "Three GeoLife trips replayed point by point, yellow where reconstruction error is high."
  - kind: image
    image: ../../assets/meichu/heatmap-phone.png
    alt: A looping, doubling-back walk recorded on a phone; nearly every point is orange or yellow, meaning high reconstruction error.
    caption: "Hackathon phone walk with loops and doubling back: nearly every point shows high error."
  - kind: image
    image: ../../assets/meichu/heatmap-geolife.png
    alt: A long staircase-shaped commute in dark purple, with two short yellow and pink stretches near the far end.
    caption: "Ordinary GeoLife commute: low error except two short stretches near the end."
links:
  - label: Code on GitHub
    href: https://github.com/kylevirtuous1211/Meichu_Hackathon_Dementia_anomaly_pattern_analysis
  - label: GeoLife dataset (Microsoft Research)
    href: https://www.microsoft.com/en-us/download/details.aspx?id=52367
---
