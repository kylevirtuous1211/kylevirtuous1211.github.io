import type { ImageMetadata } from 'astro';
import iyptTeam from '../assets/home/reel/iypt-team.webp';
import campusTour from '../assets/home/reel/campus-tour.webp';
import spanishFestival from '../assets/home/reel/spanish-festival.webp';
import walkingWithMazu from '../assets/home/reel/walking-with-mazu.jpg';
import aaaiFlag from '../assets/home/reel/aaai-flag.webp';
import aaaiTalk from '../assets/home/reel/aaai-talk.jpg';
import butterflyAward from '../assets/butterfly/award.webp';
import eurobotTeam from '../assets/home/reel/eurobot-team.webp';
import meichuStage from '../assets/home/reel/meichu-stage.webp';
import meichuSelfie from '../assets/home/reel/meichu-selfie.jpg';
import twinworldCertificate from '../assets/twinworld/certificate.png';
import dalabxTeam from '../assets/home/reel/dalabx-team.webp';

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
    image: butterflyAward,
    alt: 'Kyle, in a white shirt and a lanyard, receives a Second Place certificate from a man in a red plaid shirt in a hotel conference room at the AAAI 2025 NSF HDR Hackathon.',
    caption: '🦋 Hackathon silver',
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
    image: twinworldCertificate,
    alt: "A dark navy certificate from the ECCV 2026 TwinWorld workshop awarding kylechen1211, An Kai Chen, an Honorable Mention in the TwinWorld Challenge, with the organizer's signature blurred.",
    caption: '🏅 ECCV TwinWorld, Honorable Mention',
  },
  {
    image: dalabxTeam,
    alt: 'A group of colleagues stands in a bright office, many giving a thumbs up or a peace sign, at DALABx, the AI startup where Kyle interned.',
    caption: '🚀 Intern days at DALABx',
  },
];
