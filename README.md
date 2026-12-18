# Kyle Chen's personal site

Source for https://kylevirtuous1211.github.io, the site I walk through in interviews.
It has a short homepage and eight project pages: REMAIN, my research project on remembering past the context in streaming egocentric video, the ECCV 2026 TwinWorld Challenge, Eurobot 2026 robot vision, a wafer defect detector from my DALABx internship, 3D Gaussian splatting at NCHC, the Meichu Hackathon dementia trajectory model, the AAAI hybrid butterfly classifier, and FIAS, an explainable fitness feedback system.
Every project page tells the same story in the same order: two to four Google X-Y-Z lines on what I did, the architecture, a demo where there is one, result images where there are any, and links.

## Stack

- [Astro](https://astro.build) 7 builds a static site with no client framework; TypeScript throughout.
- Each project is one Markdown file in a typed content collection (`src/content/projects/`), checked by a Zod schema, and one shared layout (`src/layouts/ProjectLayout.astro`) renders them all.
  A content file that points at a missing image fails the build.
- Images go through Astro's image pipeline (WebP, at most 1600px wide); fonts are self-hosted.
- [Playwright](https://playwright.dev) tests the built site in five viewports, from a 320px phone to a 1440px desktop.
- `tools/` is a Python project run with [uv](https://docs.astral.sh/uv/): the asset pipeline (Pillow, PyMuPDF, imageio-ffmpeg), the architecture diagrams (SVG written with the standard library, drawn to PNG in Chromium), their source verifier, and two model reproductions (matplotlib).
- GitHub Actions runs the checks under [Test it](#test-it) on each pull request and each push to `main`; a push to `main` then builds the site and deploys it to GitHub Pages, only if every check passed.

## Run it

You need Node 24, pnpm 9, and uv.

```sh
pnpm install
pnpm dev        # http://localhost:4321
pnpm build      # writes dist/
pnpm preview    # serves dist/
```

## Test it

```sh
pnpm check                                  # astro check: types and templates
pnpm exec playwright install chromium
pnpm test                                   # builds the site, then runs every Playwright test
uv run --directory tools pytest             # the Python tools, their diagrams, and the privacy guards
uv run --directory tools python -m sitetools.tree_guard
```

The Playwright suite checks the pages in a real browser: no broken image or link, no sideways scrolling at any width, text contrast at WCAG AA, the first architecture figure visible in a 1280x600 browser window, and content rules such as which numbers must be labeled as local validation.
Its `dist` project reads the built files directly: no phone number, no email address but mine, no oversized video or image, and no em dash.

Some checks need words that must never appear in this public repo, such as a client's name.
They come from the `SITE_PRIVATE_WORDS` environment variable (comma-separated), which CI reads from a repository secret; without it, those checks skip locally and fail in CI.
`tools/sitetools/tree_guard.py` applies the same rules to every file in the repo, along with absolute home folder paths.
Every image, video, and document the asset pipeline imports (each file `tools/assets/manifest.toml` writes) has a row in `tools/assets/REVIEW.md` saying what was checked and what was decided, and CI (which sets `SITE_PUBLIC_REPO`) fails while any decision there is still pending.
A test also fails on any image, video, PDF, or other binary file under `src/` or `public/` that is not one of those files, a generated diagram, or a favicon.
Another fails on any file anywhere in the repo that carries EXIF, XMP, a GPS location, text tags, a PDF author other than mine, or a PDF comment, form field, or hidden layer, and on any binary file it cannot read (`tools/sitetools/media_metadata.py`).
It reads an image that a text file embeds as a data URI as it reads the image itself.
Both know a file by its bytes, not its name, so a JPEG saved as `.jfif` is checked as a JPEG.
The page text of every PDF in the repo, found the same way, is searched for phone numbers, addresses, and the private words (`tools/tests/test_published_pdfs.py`).

## The diagram source verifier

Five project figures are redrawn from code or reports rather than copied, and each numbered step in them makes a claim about a real system.
So every step in `tools/sitetools/diagrams/` cites a source of the form `<repo>@<commit>:<path>#<needle>`, plus more sources for anything else it states.

```sh
uv run --directory tools python -m sitetools.diagrams.verify_sources \
    --repo butterfly=<checkout> --repo meichu=<checkout> butterfly meichu
```

The verifier reads each cited file at its pinned commit with `git show`, so the checkout's current branch does not matter, and fails unless the file contains the needle.
It lists every step that fails, and a step whose accent note, one of my design decisions, cites no evidence fails too.
The wafer figure is traced from internship reports that stay private, so its sources live in an evidence file outside this repo, passed with `--evidence <file>`; without that file the verifier skips the figure and says so.
The verifier needs a local checkout of each traced repo, so it runs on a developer's machine, not in CI; CI runs its unit tests and the figure checks below.

## Redrawing a figure

Each module in `tools/sitetools/diagrams/` writes its figure as plain SVG, in DM Sans at 12px or more, drawn at the 870px of a project page's column.
`pnpm diagrams [name ...]` runs the modules, draws each SVG in Chromium as the PNG the site shows, and writes a render record to `tools/sitetools/diagrams/rendered/` with the hashes of the SVG, the PNG, and every picture the SVG uses.
A module writes every figure it draws at once (the wafer module writes its page figure and its card), so naming one of them redraws them all.
`pnpm diagrams --check` redraws every figure, fails if a committed SVG or PNG differs, and puts the committed SVGs back.
Run it on the machine that rendered the PNGs: Linux and Windows draw text with slightly different pixels, so CI does not run it.
In CI, the Python tests check that each committed SVG is byte for byte what its module writes and that its record names the committed files, and a Playwright test draws every committed SVG again, in DM Sans only, at its recorded size.

## Layout

```text
src/        pages, layouts, components, and the project Markdown
public/     files served as they are: the CV, a factsheet, demo videos
tests/      Playwright: e2e (pages in a browser), dist (the built files), build (a broken build),
            rules (the private-word and phone rules, shared with the Python guards)
tools/      Python: asset pipeline, diagrams, source verifier, privacy guards, and two model reproductions
```
