---
title: 'Eurobot 2026: Robot Vision'
emoji: 🤖
cardTitle: Camera vision for a robot
badge: 🥈 2nd at Eurobot 2026, France
period: July 2025 to May 2026
role: Vision developer, 4-person camera team. I built Camera Onboard, SolvePnP, and docking, and helped calibrate the Central Beacon homography.
order: 2
thumbnail: ../../assets/eurobot/robot-black-1.jpg
thumbnailAlt: The team's black robot on the practice table, a touch screen on its front and an ArUco tag on its top.
disclaimer: >-
  A team project by NTHU DIT Robotics. This page covers the camera team's vision system and the parts of it I built.
problem: >-
  In Eurobot 2026, robots score by moving and flipping wooden bricks tagged with ArUco markers (printed square ID tags).
  I worked on Camera Onboard, which tracks each brick's pose while our robot docks, and the Central Beacon, a table camera that tracks the board for dynamic strategy.
figures:
  - image: ../../assets/eurobot/flow-onboard.jpg
    alt: >-
      Camera Onboard flowchart: the RGB image feeds the Camera Docking Node, which outputs take info, flip info, and the hazelnut's relative pose;
      the depth image feeds the Camera Feedback Node, which outputs the take or put status.
    caption: >-
      Camera Onboard: the RGB image drives docking (which brick to take, whether to flip it, and its pose relative to the robot),
      and the depth image confirms each take or put.
      The flowchart calls a brick a hazelnut.
    provenance: original
    row: camera-onboard
  - image: ../../assets/eurobot/docking.jpg
    alt: >-
      Camera Docking: a close-up from the robot's camera of a tagged blue and yellow brick on the table, with the offset (dx, dy, dθ) drawn on it.
    caption: >-
      The offset (dx, dy, dθ) drawn on the brick is its distance and angle from the robot.
      Docking reads it from the brick's markers in the onboard camera's image.
    provenance: original
    row: camera-onboard
  - image: ../../assets/eurobot/flow-beacon.jpg
    alt: >-
      Central Beacon flowchart: depth and RGB images feed a YOLO node, which outputs region status, robbery info, and score,
      and an ArUco localization node, which outputs the poses of the small robots and of the robot.
    caption: >-
      The Central Beacon camera's depth and RGB images give the robots' poses, the region status and the score.
      Team pipeline; I helped calibrate the homography.
    provenance: original
    row: central-beacon
  - image: ../../assets/eurobot/pnp.jpg
    alt: >-
      The table seen from the Central Beacon camera, with four ArUco markers whose image points (u, v) are matched to their known table positions
      such as (0.6, 1.4) and (2.4, 0.6), and arrows from each marker back to the camera.
    caption: >-
      The four ArUco markers have known table positions, such as (0.6, 1.4), and each is matched to where it appears in the image.
      Together the matches give the beacon camera's pose (SolvePnP).
    provenance: original
    row: central-beacon
demos:
  - kind: video
    src: /media/eurobot/final.mp4
    poster: ../../../public/media/eurobot/final.jpg
    loop: false
    caption: 🏁 The final, from Planète Sciences' live stream.
collage:
  - image: ../../assets/eurobot/robot-black-2.jpg
    alt: The black robot on the practice table, its arm swinging a brick, with the white robot parked in the background.
    span: tall
  - image: ../../assets/eurobot/robot-black-1.jpg
    alt: The black robot from the front, its touch screen showing the system status, an ArUco tag on its top.
  - image: ../../assets/eurobot/robot-white-2.jpg
    alt: The white robot, R-06, holding a row of tagged bricks at its base.
  - image: ../../assets/eurobot/robot-white-1.jpg
    alt: The white robot from the side, its orange arm out and tagged bricks stacked on its front.
    span: wide
collageCaption: >-
  Our two robots on the practice table. The ArUco tags on their tops are what the Central Beacon tracks,
  and the tags on the wooden bricks are what docking lines up with.
gallery:
  title: 📸 At the competition
  photos:
    - image: ../../assets/eurobot/pit-robots.jpg
      alt: >-
        Dozens of robots in many colors lined up along the edges of two game tables, seen from above,
        with the tops of a few people's heads along the bottom edge.
      caption: '🤖 Robot traffic jam: rows of bots lined up along two game tables.'
    - image: ../../assets/eurobot/new-friend-selfie.jpg
      alt: >-
        Kyle, in glasses and a brown leather jacket, taking a selfie with a smiling member of another team in a black polo shirt,
        with a game table behind them and a few people in the background, their faces blurred.
      caption: '🤝 Achievement unlocked: a new friend from another team.'
    - image: ../../assets/eurobot/team-photo.jpg
      alt: >-
        A group photo of several robotics teams under a white tent: dozens of people in team shirts and hoodies
        around a table of robots, two flags held up behind them and a third spread across the front,
        many giving a thumbs up, with Kyle in the front.
      caption: 🎉 Three flags, a table of robots, and a lot of thumbs up.
hardParts:
  - title: Docking from the robot's own camera
    body: >-
      I had docking measure a brick's offset from the robot straight from the onboard camera.
      The robot knows only roughly where it is on the table, and measuring this way keeps that error out of the final approach.
  - title: Finding the beacon camera's pose from markers
    body: >-
      Measuring the Central Beacon camera's height and tilt by hand before every match is slow and error-prone, so I wrote the SolvePnP step that recovers the camera's pose from ArUco markers at known table positions.
  - title: One node per question, a part for each teammate
    body: >-
      I split the ROS 2 and OpenCV vision pipeline into nodes that each answer one question, such as where each robot is, so each teammate could own one and test it on its own.
      Changes came in as GitHub pull requests, and I led the code reviews.
  - title: Whiteboard sessions on the geometry
    body: >-
      My teammates on the camera team were two class years behind me, and I held whiteboard sessions on RANSAC, PnP, and homography so they would understand the math behind their modules.
results:
  - label: Eurobot 2026
    value: 2nd of 100+
    note: in France, with NTHU DIT Robotics
  - label: Camera team
    value: 4 people
    note: two subsystems, Central Beacon and Camera Onboard
links:
  - label: Eurobot
    href: https://www.eurobot.org/
---
