import type { ImageMetadata } from 'astro';
import iyptTeam from '../assets/home/reel/iypt-team.jpg';
import campusTour from '../assets/home/reel/campus-tour.jpg';
import spanishFestival from '../assets/home/reel/spanish-festival.jpg';
import walkingWithMazu from '../assets/home/reel/walking-with-mazu.jpg';
import irishDance from '../assets/home/reel/irish-dance.jpg';
import aaaiFlag from '../assets/home/reel/aaai-flag.jpg';
import aaaiTalk from '../assets/home/reel/aaai-talk.jpg';
import eurobotTeam from '../assets/home/reel/eurobot-team.jpg';
import meichuStage from '../assets/home/reel/meichu-stage.jpg';
import meichuSelfie from '../assets/home/reel/meichu-selfie.jpg';
import dalabxTeam from '../assets/home/reel/dalabx-team.jpg';

export interface ReelPhoto {
  image: ImageMetadata;
  alt: string;
  caption: string;
}

export const reelPhotos: ReelPhoto[] = [
  {
    image: iyptTeam,
    alt: "A physics team in dark suits stands on a stage holding Taiwan's flag and a Chinese Taipei sign at the IYPT physics tournament.",
    caption: '🥈 IYPT, suits required',
  },
  {
    image: campusTour,
    alt: 'Visitors and hosts in suits give a thumbs up in front of a calligraphy wall, one holding a gift bag, on an NTHU campus tour.',
    caption: '🧭 Guide duty, thumbs up',
  },
  {
    image: spanishFestival,
    alt: 'A large group smiles in a classroom, with dancers projected on the screen behind them, at an NTHU Global Program Spanish festival workshop.',
    caption: '💃 Spanish dance, class photo',
  },
  {
    image: walkingWithMazu,
    alt: 'Walkers pose on a town street in front of old shopfronts on Walking with Mazu, a two-day walk through Changhua, Yuanlin, and Taichung.',
    caption: '🚶 Walking with Mazu',
  },
  {
    image: irishDance,
    alt: 'A crowd of participants stands and crouches close together in a bright room after an NTHU Global Program Irish dance night.',
    caption: '☘️ Irish dance night, crew',
  },
  {
    image: aaaiFlag,
    alt: 'A person holds a purple National Tsing Hua University banner beside large lit-up AAAI letters at the conference where the butterfly project was presented.',
    caption: '🏫 AAAI, flag deployed',
  },
  {
    image: aaaiTalk,
    alt: 'A speaker with a lanyard talks into a microphone at a podium, a slide on the screen beside them, at the AAAI conference.',
    caption: '🎤 AAAI, our turn to talk',
  },
  {
    image: eurobotTeam,
    alt: "A large robotics team in black shirts poses with Taiwan's flag, a university banner, and small robots after taking 2nd place at Eurobot 2026.",
    caption: '🤖 Eurobot silver, full squad',
  },
  {
    image: meichuStage,
    alt: 'Six teammates on a stage hold a first place certificate in front of the Meichu Hackathon banner, after winning its Maker Track.',
    caption: '🏆 Meichu, first place',
  },
  {
    image: meichuSelfie,
    alt: 'A selfie on a crowded hall floor, teammates leaning in over tables of laptops and cables during the Meichu Hackathon.',
    caption: '💻 Hackathon floor, mid-build',
  },
  {
    image: dalabxTeam,
    alt: 'A group of colleagues stands in a bright office, many giving a thumbs up or a peace sign, at DALABx, the AI startup where Kyle interned.',
    caption: '🚀 Intern days at DALABx',
  },
];
