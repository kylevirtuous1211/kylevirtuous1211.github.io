---
title: Wafer Defects at DALABx
emoji: 🏭
cardTitle: Software and AI at a startup
badge: 💼 Startup intern, 2025 to 2026
period: September 2025 to June 2026
role: "Software and AI intern."
order: 5
xyz:
  - "I raised defect recall on wafer images from 0.500 (YOLO26s alone) to 0.692, as precision fell from 0.591 to 0.514 (27 test images, seed 0), by merging YOLO26s and RT-DETR-L with Weighted Boxes Fusion after training on 178 labeled images."
  - "I kept the test score free of tuning leaks, by tuning thresholds on validation only, scoring the 27-image test set once and matching my mAP50 code to Ultralytics' built-in version, then reported the swing of about +/-10 pt mAP50 between training seeds."
  - "I wrote the pytest tests and Casbin role checks for the company's LLM-powered probe-card diagnostic backend, then rebuilt its structure as a public demo whose CI passes 89 tests, 9 of them end to end through Nginx."
thumbnail: ../../assets/diagrams/wafer-card.png
thumbnailAlt: A wafer with two defects goes to two detectors, YOLO and RT-DETR. Their boxes merge into one. An orange arrow loops back from the merged box to the detectors.
thumbnailFit: contain
figures:
  - image: ../../assets/diagrams/wafer.png
    alt: >-
      Four numbered steps that form a loop.
      1, YOLO + RT-DETR: a new batch of wafers, drawn as a plain disc with a die grid, goes to two detectors.
      Each detector finds defect boxes.
      2, Weighted Boxes Fusion: the two models' overlapping boxes merge into one pre-label.
      3, X-AnyLabeling: in a labeling window, the client fixes the pre-labels.
      4, Dataset: the corrected batch joins the dataset.
      An orange arrow runs from the dataset back to the detectors, because both models retrain on it.
      Marked as Kyle's design decisions: recall first, and building the loop.
    caption: "YOLO and RT-DETR pre-label each batch, the client corrects the merged boxes, and both retrain."
    provenance: redrawn-from-reports
  - image: ../../assets/diagrams/dalabx-backend.png
    alt: >-
      Four numbered steps that follow one call.
      1, Nginx, drawn as a wall with one opening: it is the only public entry, and a call aimed anywhere else stops at the wall.
      2, FastAPI, drawn as an app window with a padlock: the call carries a token, and the app checks it.
      3, Casbin, drawn as a person with a role badge beside a policy sheet of ticks and crosses: it checks the caller's role.
      4, Data and LLM stub, drawn as a database and a dashed robot: the data lives in memory, and no real LLM is called.
      Under the steps, a bar for each layer of tests spans the steps it covers.
      Unit tests cover the last three steps, each one alone.
      API tests cover the same three steps together, without Nginx.
      End-to-end tests run Nginx and the app in Docker Compose and cover all four steps.
      Marked as Kyle's design decision: every end-to-end test call goes through Nginx.
    caption: "My public rewrite of the diagnostic backend's shape: Nginx, FastAPI, Casbin, data and an LLM stub."
    provenance: redrawn
demos:
  - kind: terminal
    file: pytest-output.txt
    caption: "Backend demo unit and API tests from its public CI run: 80 passed."
  - kind: terminal
    file: e2e-output.txt
    caption: "End-to-end tests through Nginx, including a viewer POST that Casbin rejects with 403."
links:
  - label: Backend demo on GitHub
    href: https://github.com/kylevirtuous1211/probe-card-diagnostics-demo
  - label: CI run on GitHub Actions
    href: https://github.com/kylevirtuous1211/probe-card-diagnostics-demo/actions/runs/43831406359
---
