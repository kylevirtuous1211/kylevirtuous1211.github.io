// Site-wide copy and links shared by the homepage, the nav, and the footer.

export interface SiteLink {
  label: string;
  href: string;
  emoji: string;
}

export const links: SiteLink[] = [
  { label: 'CV', href: '/An_Kai_Chen_Resume.pdf', emoji: '📄' },
  { label: 'GitHub', href: 'https://github.com/kylevirtuous1211', emoji: '🐙' },
  { label: 'LinkedIn', href: 'https://www.linkedin.com/in/kyle-chen-64aa7b276/', emoji: '💼' },
  { label: 'Email', href: 'mailto:kylechen.ankai@gmail.com', emoji: '✉️' },
];

export const cvLink = links.find(link => link.label === 'CV')!;

export const researchInterests: string[] = ['video understanding', 'predictive coding', 'scene generation', 'robotics'];

export interface OngoingProject {
  label: string;
  href: string;
  description: string;
}

// Crossed flags, not the Japanese flag: Windows has no flag emoji and draws that one as the letters JP
// (and a green map of Japan disappears on the green pill).
export const ongoingProjects: OngoingProject[] = [
  {
    label: '📡 SplatServe',
    href: 'https://github.com/kylevirtuous1211/SplatServe-Serving-Live-Feed-Forward-3D-Gaussian-Splatting-to-Many-Users-on-One-GPU',
    description:
      "I lead the team building SplatServe, our virtualization course project in my first semester as a master's student, which now serves live 3D Gaussian splatting to 14 users, up from 4, on one RTX 6000 Ada within a 1 s p95 latency limit, by cutting the work done per update.",
  },
  {
    label: '🎌 N2 Daily',
    href: 'https://github.com/kylevirtuous1211/N2-daily',
    description: 'I built a JLPT N2 study app with 10 to 30 minute daily practice tests and Anki flashcards.',
  },
];

// The user's own intro and fun fact, in the user's words. The facts line comes first, for a reader who does not know
// yet who the user is.
export const introFacts: string =
  "I'm a first-year master's student in Information Systems and Applications at NTHU in Taiwan, researching video understanding, scene generation, and predictive coding.";

export const intro: string =
  'Currently a TA, researcher, engineer and gym rat. I love challenging myself and doing projects with friends who have the same vision!';

export const funFact: string =
  'Away from the keyboard, chess ♟️ and marathons 🏃 are my favorite things to do!';

export interface Paper {
  title: string;
  href: string;
  venue: string;
  authorship: string;
}

// Co-authors are never named on the site; the authorship line says only where Kyle stands.
export const papers: Paper[] = [
  {
    title: 'REMAIN: Remembering Past the Context in Streaming Egocentric Video',
    href: 'https://arxiv.org/abs/2612.05562',
    venue: 'arXiv 2026',
    authorship: 'First author',
  },
  {
    title: 'Langevin Temporal Predictive Coding: From Point Estimates to Posterior Distributions',
    href: 'https://openreview.net/forum?id=qYLljrZmmE',
    venue: 'ICLR 2027 (accepted)',
    authorship: 'Co-author',
  },
  {
    title: 'The Readout Decides Which Hopfield Networks Have a Constant-Metric Energy',
    href: 'https://openreview.net/forum?id=7YXKKMgXl2',
    venue: 'ICLR 2027 (accepted)',
    authorship: 'Co-author',
  },
];

export interface TeachingItem {
  label: string;
  description: string;
}

export const teachingIntro: string = 'TA for two NTHU courses, Fall 2026. I designed one homework in each.';

export const teaching: TeachingItem[] = [
  {
    label: '📷 Computer Vision',
    description:
      'I designed Homework 2 for 55 students: from phone photos of a desk, they implement incremental structure from motion to recover six camera poses, measure two figures\' real heights with four 5 cm ArUco markers as the ruler, and write stereo matching from scratch.',
  },
  {
    label: '🌀 Intro to Machine Learning',
    description:
      'I designed Homework 4 for 155 students, who build a diffusion model step by step (noising, CNN denoising autoencoder, U-Net) on oracle bone characters the class handwrote, to generate new ones and restore damaged rubbings.',
  },
];
