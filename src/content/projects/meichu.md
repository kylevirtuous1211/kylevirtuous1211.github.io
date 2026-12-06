---
title: 'Meichu Hackathon 2025: Dementia Trajectory Anomalies'
emoji: 🧓
cardTitle: Odd movement from GPS logs
badge: 🥇 Meichu Hackathon 2025 · 1st, Maker Track
period: Fall 2025
role: Main designer of the algorithm; teammates designed a watch for people with dementia in CAD and made the slides.
order: 6
thumbnail: ../../../public/media/meichu/replay.jpg
thumbnailAlt: A GPS trace drawn point by point, most of it dark purple and one stretch glowing yellow where the model flags it.
problem: >-
  People in early dementia can lose their way on routes they have walked for years.
  The goal is to flag the stretches where someone's movement stops looking like an ordinary trip,
  using only a phone's GPS log and no labeled examples of anyone getting lost.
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
    caption: >-
      An autoencoder learns to reconstruct ordinary movement.
      A window (a run of 50 consecutive GPS steps) that it reconstructs badly counts as unusual.
    provenance: redrawn
demos:
  - kind: video
    src: /media/meichu/replay.mp4
    poster: ../../../public/media/meichu/replay.jpg
    loop: true
    caption: >-
      Look for the yellow stretches, where the reconstruction error is high. These are three trips from GeoLife (a public GPS dataset
      from Microsoft Research), each point colored by the worst error of any window it falls in. The alarm cutoff is the code's
      default 99.9th percentile of training-window errors. Of user 001's trips with 300 to 3,000 points, these three have the most
      points above it. In the first, a GPS jump crosses it; in the second, a stretch where the route doubles back.
      I made this replay by re-running the repo's own code and saved model.
  - kind: image
    image: ../../assets/meichu/heatmap-phone.png
    alt: A looping, doubling-back walk recorded on a phone; nearly every point is orange or yellow, meaning high reconstruction error.
    caption: >-
      From the hackathon: a walk the team recorded on a phone, wandering and doubling back.
      The model reconstructs almost none of it well: orange and yellow mean high reconstruction error.
      Each heatmap has its own color scale, so the same color can mean a different error here and in the commute below.
  - kind: image
    image: ../../assets/meichu/heatmap-geolife.png
    alt: A long staircase-shaped commute in dark purple, with two short yellow and pink stretches near the far end.
    caption: >-
      From the hackathon: an ordinary GeoLife commute for comparison. Almost all of it is reconstructed well;
      only two short stretches near the end stand out.
hardParts:
  - title: The textbook alarm cutoff never fired, so I switched to a percentile
    body: >-
      When I looked at the training reconstruction errors, a handful of enormous ones had pushed the textbook cutoff (the mean plus 3 standard deviations) to 668.
      The mean error was 0.52, so almost no window could cross that cutoff.
      I dropped it for a percentile threshold and tried several percentiles to balance sensitivity against false alarms.
  - title: Feeding the model steps between points
    body: >-
      Raw coordinates would teach the model one city's map.
      It sees standardized steps instead (the change in latitude, longitude and time from one point to the next) and learns how people move.
  - title: One stretch for the caregiver to read
    body: >-
      One bad GPS fix can spoil every window that contains it, and an alarm per window would flicker.
      I required 10 windows in a row over the threshold for one alarm and colored each heatmap point by its worst window, so a caregiver sees one stretch instead of a scatter of dots.
  - title: The plain autoencoder over the attention variant
    body: >-
      I also built a variant with attention, which lets the decoder look back at every input step while it reconstructs.
      For both deploy scripts I chose the plain LSTM autoencoder (LSTM is a kind of recurrent network).
      In anomaly detection, the better a decoder copies its input, the better it also reconstructs the unusual tracks it should flag.
results:
  - label: Meichu Hackathon 2025
    value: 1st
    note: Maker Track
  - label: Training windows
    value: 19.2 M
    note: 50-step windows from 182 GeoLife users
links:
  - label: Code on GitHub
    href: https://github.com/kylevirtuous1211/Meichu_Hackathon_Dementia_anomaly_pattern_analysis
  - label: GeoLife dataset (Microsoft Research)
    href: https://www.microsoft.com/en-us/download/details.aspx?id=52367
---
