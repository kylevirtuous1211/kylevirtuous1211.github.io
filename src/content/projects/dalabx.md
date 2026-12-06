---
title: Wafer Defects at DALABx
emoji: 🏭
cardTitle: Software and AI at a startup
badge: 💼 Startup internship · 2025 to 2026
period: September 2025 to June 2026
role: Software and AI engineering intern; I worked on the backend, then built the defect detector.
order: 5
thumbnail: ../../assets/diagrams/wafer-card.png
thumbnailAlt: A wafer with two defects goes to two detectors, YOLO and RT-DETR. Their boxes merge into one. An orange arrow loops back from the merged box to the detectors.
thumbnailFit: contain
problem: >-
  Find defects such as scratches and clusters in a client's wafer images, with only 178 labeled images.
  The detector screens images before human review, so a missed defect costs more than a false alarm.
disclaimer: This page describes my internship work at a high level. The backend demo is a rewrite I made to mirror the architecture; it is not company code and contains no company data.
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
    caption: >-
      Two common object detectors, YOLO and RT-DETR, pre-label each new batch, and the client corrects their merged boxes.
      Each corrected batch joins the dataset, and both models retrain on it.
      Redrawn from my internship's handover and benchmark reports; no client data, images, or code appear here.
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
    caption: >-
      The backend demo, my public rewrite of the diagnostic system's backend shape (more below).
    provenance: redrawn
demos:
  - kind: terminal
    file: pytest-output.txt
    caption: >-
      Look at the last line of the box (scroll to it): 80 passed.
      These are the backend demo's unit and API tests, copied unedited from its public GitHub Actions run.
      GitHub's log masking printed two test names that hold a Bearer header as ***.
  - kind: terminal
    file: e2e-output.txt
    caption: >-
      Every request in these end-to-end tests goes through Nginx (the web server in front of the app).
      One such request is a viewer's POST that Casbin (an access-control library) turns away with 403.
      The tests are from the same run, where Docker Compose starts Nginx and the API.
hardParts:
  - title: Results that changed between seeds
    body: >-
      Retraining with another seed gave a very different balance of precision and recall.
      I cached every prediction, tried a range of thresholds on the validation set, and applied the winner to the test set once.
      I also compared my own code for mAP50 (a standard detection score) with Ultralytics' built-in version on the same predictions before relying on it.
  - title: Recall first, because people review the output
    body: >-
      Reviewers read what the detector flags.
      A defect it misses never reaches them, while a false alarm costs a glance.
      Thresholding the boxes of RT-DETR-L and YOLO26s separately, then merging them with Weighted Boxes Fusion, raised recall from 0.500 with YOLO26s alone to 0.692, at some cost in precision.
      I recommended that setup for deployment.
  - title: Small defects and a small dataset
    body: >-
      Clusters are about 11 px across at the 640 px training size.
      Sliced inference (SAHI), which runs the detector on zoomed-in tiles of the image, barely helped, probably for lack of data.
      I handed over the next steps: more data first, then a larger input size or a higher-resolution detection head.
  - title: A pre-label and correction loop with the client
    body: >-
      More labeled data mattered most, so I made the pipeline write pre-labels as X-AnyLabeling JSON for the client to correct and send back, and each corrected batch joins the dataset.
      I picked that tool because it is free, easy to install, and keeps each image beside its labels.
  - title: Testing the company's API against a mock database
    body: >-
      On the company's backend I brought up the server, pointed it at a mock database, and had a mock session call the API.
      My cases covered reads and writes, empty input, exact and looser search (what should and should not come back), and deletions that really remove the record.
results:
  - label: Recall with both detectors fused
    value: '0.692'
    note: YOLO26s alone 0.500, RT-DETR-L alone 0.462; on 27 test images (26 boxes), about ±5 pt per metric
  - label: Precision with both detectors fused
    value: '0.514'
    note: YOLO26s alone 0.591, RT-DETR-L alone 0.480
  - label: F1 with both detectors fused
    value: '0.590'
    note: F1 balances precision and recall; YOLO26s alone 0.542, RT-DETR-L alone 0.471
  - label: Seed variance
    value: ±10 pt
    note: mAP50 between training seeds; every number here is seed 0, so read them as rough
links:
  - label: Backend demo on GitHub
    href: https://github.com/kylevirtuous1211/probe-card-diagnostics-demo
  - label: CI run on GitHub Actions
    href: https://github.com/kylevirtuous1211/probe-card-diagnostics-demo/actions/runs/43831406359
---

In the first half of my internship, I worked on the backend of an <span class="no-break">LLM-powered</span> diagnostic system for probe cards, the boards that contact a wafer's chips during testing.
The system was built on FastAPI, a Python web framework.
I set up its Casbin <span class="no-break">role-based</span> access control and its Nginx config, and I wrote its pytest tests.
In the second half, I moved to the wafer defect research above.
All of that work was on the company's backend, whose code belongs to the company, so I rebuilt its structure from scratch as a small public demo.
It is a rewrite that mirrors the architecture; it is not company code and holds no company data.

- **One way in.** Nginx is the only public entry point.
  It forwards `/api/*` to the FastAPI app with the prefix stripped exactly once, and answers anything else with its own 404.
- **Routers and roles.** The app is split into `auth`, `probe_cards`, `diagnostics`, and `admin` routers.
  Every protected route depends on `require(obj, act)`, which checks the caller's role against a Casbin policy.
  The roles are viewer, engineer, and admin, and each inherits the one below it.
  A missing or bad token is a 401; a role without the permission is a 403 before the handler runs.
- **LLM stub.** The diagnosis call returns fixed text, so the demo never calls a model.
- **Tests in three layers.** Unit tests pin the policy matrix, API tests drive the app over HTTP with FastAPI's `TestClient`, and <span class="no-break">end-to-end</span> tests run Nginx and the app under Docker Compose and send every request through Nginx.
  The two terminals above are those tests, copied from CI.
