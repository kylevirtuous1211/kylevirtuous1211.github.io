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
  { label: 'Instagram', href: 'https://www.instagram.com/magic_logic1211/', emoji: '📷' },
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
    description: 'Serves live 3D Gaussian splatting to many users from one GPU. So far it fits 14 users, up from 4.',
  },
  {
    label: '🎌 N2 Daily',
    href: 'https://github.com/kylevirtuous1211/N2-daily',
    description: 'A JLPT N2 study app with 10 to 30 minute daily practice tests and Anki flashcards.',
  },
];

export const notCoding: string[] = [
  '🥈 IYPT physics silver',
  '🧭 Campus tour guide',
  '💃 Irish dance night organizer',
  '🗣️ TOEIC 945',
];

// The user's own intro and fun fact, in the user's words. The facts line comes first, for a reader who does not know
// yet who the user is.
export const introFacts: string =
  "I'm a first-year master's student in Information Systems and Applications at NTHU in Taiwan, researching video understanding, scene generation, and predictive coding.";

export const intro: string =
  'Currently a TA, researcher, engineer and gym rat. I love challenging myself and doing projects with friends who have the same vision!';

export const funFact: string =
  'Away from the keyboard, chess ♟️ and marathons 🏃 are my favorite things to do!';
