# Ananthu Study

Learn Smarter. Prepare Better. Achieve More.

A mobile-first exam preparation library starting with Kerala SSLC, Plus One and Plus Two. The long-term aim is to support more boards across India.

## Milestone 4.1 — private reconstruction

[Digitisation setup, reference measurements, review workflow and limitations](docs/digitization.md). The optional Python workflow creates private drafts. Questions are English-only by default (`--question-languages en`); Malayalam question processing is dormant and runs only with `--question-languages en,ml`. The cover always carries both English and Malayalam instructions. Windows setup: `scripts/setup-digitization.ps1`, then `python -m digitize_tool doctor` and `convert`. Drafts need human verification before use. No PDFs or generated artifacts are committed. Academic sign-off and redistribution approval remain separate.

## Milestone 4

[Content intake, inventory templates, approvals, benchmarks and M5 checks](docs/content/README.md)

Use Python 3.12 and Node 24 for content intake. Keep originals and review files outside this repository. No TypeScript edits are needed to add approved documents.

The homepage and footer open filtered views of the Question Papers catalogue. Students can browse subjects and share a selection while materials are being prepared. The PDF study workspace is available to approved documents. The production catalogue remains empty. No database, accounts or deployment are required.

[Study workspace guide, screenshots, implementation notes and test evidence](docs/study/README.md)

Use Node 24. Run `npm ci`, then `npm run dev`. The predev and prebuild scripts copy locally installed PDF.js assets. A real viewer link has the form `/study?id=RESOURCE_ID&page=2`. Unknown IDs show an unavailable state. To try the synthetic documents, follow the isolated test instructions in the study guide.

## Local development

Use Node.js 24 and npm. From the repository root, run `npm ci`, then `npm run dev`. Open [localhost](http://localhost:3000). No credentials are required.

| Command | Purpose |
| --- | --- |
| npm run lint | Check Next.js and React conventions |
| npm run typecheck | Generate route types and check TypeScript |
| npm test | Check navigation, metadata, taxonomy, URL parsing, search, filtering and resource cards with Node's test runner |
| npm run build | Generate the production application |
| npm start | Serve the completed build locally |

CI runs installation and all four checks for pull requests targeting main and pushes to main. For manual QA, check each route at 320, 360, 390, 768, 1024 and 1440px widths, open and close navigation with Escape, and follow all three class links.

## Structure

- `src/app` contains Next.js App Router pages, shared layout, Tailwind CSS styles, robots rules and sitemap.
- `src/data.ts` holds navigation, academic categories and SEO helpers.
- `src/sections.tsx` and `src/illustration.tsx` render shared React content and original SVG artwork on the server.
- `src/nav.tsx` manages the responsive menu. Lucide provides icons and Fontsource bundles Manrope locally.
- `site.test.mjs` contains automated checks.

## Release planning

No deployment is configured. Before a future release, set SITE_URL to the confirmed absolute HTTPS origin in the build environment and rebuild. Without it, robots disallows crawling, the sitemap has no entries and canonical links are omitted. Use a Next.js-compatible free host after checking usage limits.

Next, verify redistribution rights and metadata for a small pilot collection, then test reading and exports with the approved documents. Add checked solutions, study notes and a verified contact channel as they become available.

## Visual review

| Page | Desktop | Mobile |
| --- | --- | --- |
| Home | [1440px](docs/1440.jpg) | [360px](docs/360.jpg) |
| Question papers | [1440px](docs/1440-question-papers.jpg) | [360px](docs/360-question-papers.jpg) |
| Filtered catalogue | [1440px](docs/1440-filtered.jpg) | [360px](docs/360-filtered.jpg) |
| Study resources | [1440px](docs/1440-resources.jpg) | [360px](docs/360-resources.jpg) |

The header, footer and browser icon share the same SVG in `src/app/icon.svg`. The global stylesheet defines the colour, typography, spacing and shape tokens. For menu QA, test Escape, clicking outside, tabbing out and resizing to desktop. Check the 404 recovery link and the focus outline on class links.

## Static hosting assessment

The standard Next.js build remains the default. Run `STATIC_EXPORT=1 npm run build` for static files in out. Configure extensionless HTML URLs, preserve query strings, serve .mjs as JavaScript and return the generated 404 for unknown paths. Use HTTPS for secure browser APIs. Host at the origin root. Rebuild when documents or metadata change. Use a clean checkout without QA assets or test flags for release.

## Academic discovery

Try `/question-papers?class=plus-one&stream=commerce&subject=computer-application&exam=christmas&year=2025`. This identifies a selection, not a document. No test fixtures are imported into the app.

### Taxonomy

The starter subject pools, languages, media, exams and class assignments are **provisional**. They are not an official syllabus, a list of permitted school combinations or evidence that any particular exam took place.

In `src/catalogue/taxonomy.ts`, board IDs select grade IDs. Each grade defines common subjects, optional stream pools and allowed exams. SSLC uses only common subjects. Plus One and Plus Two share a starter pool for Science, Commerce and Humanities. Students can browse without specifying a stream. A stream lists possible subjects across combinations, not a mandatory timetable.

To add a subject, give it a stable kebab-case key in subjects, optionally add aliases, and reference the key in common or the appropriate groups. Reuse IDs for shared subjects. To add a board, configure its grade IDs, subjects, exams, year range and media, and update any board-specific landing copy. Keep the home shortcuts in src/data.ts aligned with grades. Run npm test after changing taxonomy.

### URL and results

| Parameter | Values |
| --- | --- |
| board | kerala by default |
| class | sslc, plus-one, plus-two |
| stream | science, commerce, humanities for higher secondary |
| subject | Configured slug such as computer-application |
| exam | onam, christmas, model, annual, improvement or say, subject to class configuration |
| year | Board start year (2017) through current year |
| medium | english or malayalam |
| type | paper, answer-key, solution, notes, revision or model |
| q | Free text up to 120 characters |

The URL is read in the browser after hydration. The initial static page uses the default selection. Selectors combine with AND. Incompatible selections are dropped, malformed filter values produce a notice and unknown keys are ignored. Clear all returns to the base route. Back and forward restore filters. Successive keystrokes within a search edit replace the current history entry.

Search checks case-insensitive word prefixes across metadata, including aliases, with all terms required. Before publication, subject suggestions match academic names and aliases. Document-only queries may return nothing. Results are deduplicated by ID, ordered by descending year then ID and displayed 24 at a time. Filtering scans the local manifest. Benchmark representative volumes and split manifests by board or grade before shipping a large catalogue.

### Resource integration

- **M3** — Pass ResourceCard an actions callback receiving the stable ID. resolveDocument returns an opaque document reference only for available records. Resolve that reference in the viewer layer. Pending, missing or unavailable files have no actions.
- **M4** — The CLI generates public/papers/approved/manifest.json and digest-named PDFs together. Build from a prepared checkout. Keep the committed manifest empty while the pilot is private.
- **M5** — Preserve query strings on static hosts and serve the same question-papers HTML for every selection. Follow the export notes above. Rebuild when the manifest or year options change.

### Browser checks

CI runs the six-width catalogue suite and the Physics and reader suites against an isolated static export. See [browser setup](docs/study/README.md) for local commands and limitations.
