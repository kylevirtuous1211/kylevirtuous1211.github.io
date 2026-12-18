---
title: 'Eurobot 2026: Robot Vision'
emoji: 🤖
cardTitle: Camera vision for a robot
badge: 🥈 2nd at Eurobot 2026, France
period: July 2025 to May 2026
role: "Vision developer, camera team of 4."
order: 2
xyz:
  - "I helped my team place 2nd of 100+ teams at Eurobot 2026 in France, by writing the onboard vision that tracks ArUco-tagged bricks for docking, in C++ with ROS 2 and OpenCV at about 30 FPS on an AMD Ryzen CPU."
  - "I estimated a brick cluster's center to within 0.5 cm (checked with a ruler), by reading the brick's offset from the robot (dx, dy, dθ) from its ArUco tags with SolvePnP on the onboard camera, where our earlier robots docked on IMU and sensor fusion alone."
  - "I replaced hand measurement of the Central Beacon camera's height and tilt before every match, by writing a C++ SolvePnP step that recovers the camera's pose from four ArUco markers at known table positions, on a Jetson Orin Nano running at about 15 FPS."
  - "I taught PnP (camera pose estimation) online to the younger members of my camera team, and designed a Colab exercise for them to practice it."
thumbnail: ../../assets/eurobot/robot-black-1.jpg
thumbnailAlt: The team's black robot on the practice table, a touch screen on its front and an ArUco tag on its top.
figures:
  - image: ../../assets/eurobot/flow-onboard.jpg
    alt: >-
      Camera Onboard flowchart: the RGB image feeds the Camera Docking Node, which outputs take info, flip info, and the hazelnut's relative pose;
      the depth image feeds the Camera Feedback Node, which outputs the take or put status.
    caption: "Camera Onboard: RGB drives docking, and depth confirms each take or put."
    provenance: original
    row: camera-onboard
  - image: ../../assets/eurobot/docking.jpg
    alt: >-
      Camera Docking: a close-up from the robot's camera of a tagged blue and yellow brick on the table, with the offset (dx, dy, dθ) drawn on it.
    caption: "A brick's offset (dx, dy, dθ) from the robot, read from its markers in the onboard camera."
    provenance: original
    row: camera-onboard
  - image: ../../assets/eurobot/flow-beacon.jpg
    alt: >-
      Central Beacon flowchart: depth and RGB images feed a YOLO node, which outputs region status, robbery info, and score,
      and an ArUco localization node, which outputs the poses of the small robots and of the robot.
    caption: "Central Beacon: depth and RGB images give robot poses, region status and score."
    provenance: original
    row: central-beacon
  - image: ../../assets/eurobot/pnp.jpg
    alt: >-
      The table seen from the Central Beacon camera, with four ArUco markers whose image points (u, v) are matched to their known table positions
      such as (0.6, 1.4) and (2.4, 0.6), and arrows from each marker back to the camera.
    caption: "Four ArUco markers at known table positions give the beacon camera's pose with SolvePnP."
    provenance: original
    row: central-beacon
demos:
  - kind: video
    src: /media/eurobot/final.mp4
    poster: ../../../public/media/eurobot/final.jpg
    loop: false
    caption: "The Eurobot 2026 final, from Planète Sciences' live stream."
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
collageCaption: "Our two robots on the practice table."
gallery:
  title: 📸 At the competition
  photos:
    - image: ../../assets/eurobot/pit-robots.jpg
      alt: >-
        Dozens of robots in many colors lined up along the edges of two game tables, seen from above,
        with the tops of a few people's heads along the bottom edge.
      caption: "Robots lined up along two game tables."
    - image: ../../assets/eurobot/new-friend-selfie.jpg
      alt: >-
        Kyle, in glasses and a brown leather jacket, taking a selfie with a smiling member of another team in a black polo shirt,
        with a game table behind them and a few people in the background, their faces blurred.
      caption: "With a member of another team at the competition."
    - image: ../../assets/eurobot/team-photo.jpg
      alt: >-
        A group photo of several robotics teams under a white tent: dozens of people in team shirts and hoodies
        around a table of robots, two flags held up behind them and a third spread across the front,
        many giving a thumbs up, with Kyle in the front.
      caption: "Several teams and their robots under one tent at Eurobot 2026."
links:
  - label: Eurobot
    href: https://www.eurobot.org/
---
