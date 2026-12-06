import { defineCollection } from 'astro:content';
import { glob } from 'astro/loaders';
import { z } from 'astro/zod';
import { ROLE_LEAD, ROLE_TITLE_MAX_LENGTH } from './role-lead';

// One Markdown file per project page. Every image goes through `image()`, so a path to a
// missing file fails the build instead of shipping a broken image.
const projects = defineCollection({
  loader: glob({ pattern: '*.md', base: './src/content/projects' }),
  schema: ({ image }) =>
    z.object({
      title: z.string(),
      emoji: z.string(),
      cardTitle: z.string(),
      badge: z.string(),
      period: z.string(),
      // It starts with its title, which the title block keeps on one line (src/role-lead.ts).
      role: z
        .string()
        .regex(
          ROLE_LEAD,
          `start the role with its title: at most ${ROLE_TITLE_MAX_LENGTH} characters, then a comma, semicolon, or full stop`,
        ),
      order: z.number().int(),
      thumbnail: image(),
      thumbnailAlt: z.string(),
      // cover fills the 16:9 card and crops; contain shows a figure whole (with its labels) on white.
      thumbnailFit: z.enum(['cover', 'contain']).default('cover'),
      problem: z.string(),
      figures: z
        .array(
          z.object({
            image: image(),
            alt: z.string(),
            caption: z.string(),
            provenance: z.enum(['original', 'redrawn', 'redrawn-from-reports']),
            // Neighboring figures with the same row sit side by side on a laptop and stack on a phone.
            row: z.string().optional(),
          }),
        )
        .min(1),
      demos: z
        .array(
          z.discriminatedUnion('kind', [
            z.object({ kind: z.literal('image'), image: image(), alt: z.string(), caption: z.string() }),
            z.object({
              kind: z.literal('video'),
              src: z.string().startsWith('/media/'),
              poster: image(),
              caption: z.string(),
              loop: z.boolean().default(false),
            }),
            z.object({
              kind: z.literal('terminal'),
              file: z.string(),
              caption: z.string(),
              // A paragraph of a model's reply wraps; a captured log keeps each line whole and scrolls sideways.
              wrap: z.boolean().default(false),
            }),
          ]),
        )
        .default([]),
      // A demo video shown first, right under the title block and before the problem, as a paper's teaser sits under
      // its title (Kyle's request of 2026-11-23 for NCHC: the demo before the architecture). Never looped or
      // autoplayed: it is a narrated walk-through to start on cue, not a background loop.
      teaser: z.object({ src: z.string().startsWith('/media/'), poster: image(), caption: z.string() }).optional(),
      // Photos shown as one collage after the demos; `tall` spans two rows, `wide` two columns.
      collage: z
        .array(z.object({ image: image(), alt: z.string(), span: z.enum(['tall', 'wide', 'normal']).default('normal') }))
        .optional(),
      collageCaption: z.string().optional(),
      // A small set of captioned photos after the collage, under a heading of its own (Eurobot's photos from the
      // competition). Each photo shows whole, with its own caption, so no frame crops a face at its edge.
      gallery: z
        .object({
          title: z.string(),
          photos: z.array(z.object({ image: image(), alt: z.string(), caption: z.string() })).min(2),
        })
        .optional(),
      hardParts: z.array(z.object({ title: z.string(), body: z.string() })).min(3).max(5),
      results: z.array(z.object({ label: z.string(), value: z.string(), note: z.string().optional() })),
      // Charts and screenshots that back up the numbers (leaderboards, sweeps); shown under them.
      resultImages: z.array(z.object({ image: image(), alt: z.string(), caption: z.string() })).default([]),
      links: z.array(z.object({ label: z.string(), href: z.string() })),
      disclaimer: z.string().optional(),
    }),
});

export const collections = { projects };
