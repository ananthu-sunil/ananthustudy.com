# Ananthu Study

Learn Smarter. Prepare Better. Achieve More.

A mobile-first exam preparation library starting with Kerala SSLC, Plus One and Plus Two. The long-term aim is to support more boards across India.

## Milestone 2

The homepage and footer open filtered views of the Question Papers catalogue. Students can browse subjects and share a selection while materials are being prepared. No papers, downloads, database or contact form are live.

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

Next, verify redistribution rights and metadata for a small pilot collection, then add accessible PDF viewing and downloads. Add checked solutions, study notes and a verified contact channel as they become available.

## Visual review

| Page | Desktop | Mobile |
| --- | --- | --- |
| Home | [1440px](docs/1440.jpg) | [360px](docs/360.jpg) |
| Question papers | [1440px](docs/1440-question-papers.jpg) | [360px](docs/360-question-papers.jpg) |
| Filtered catalogue | [1440px](docs/1440-filtered.jpg) | [360px](docs/360-filtered.jpg) |
| Study resources | [1440px](docs/1440-resources.jpg) | [360px](docs/360-resources.jpg) |

The header, footer and browser icon share the same SVG in `src/app/icon.svg`. The global stylesheet defines the colour, typography, spacing and shape tokens. For menu QA, test Escape, clicking outside, tabbing out and resizing to desktop. Check the 404 recovery link and the focus outline on class links.

## Static hosting assessment

The standard Next.js build remains the default. A separate Milestone 1.1 Node 24 trial with Next.js 16.5.3 produced all five HTML pages, 404.html, robots.txt and sitemap.xml. For a future static-only host, set `output: "export"` in Next config and declare `export const dynamic = "force-static"` in both src/app/robots.ts and src/app/sitemap.ts. Without these declarations the export trial failed on the metadata routes. Run `npx next build --webpack` and inspect the out directory. Configure the host to resolve extensionless URLs to HTML and serve the custom 404 with the correct status. Rebuild whenever the origin or catalogue changes. Revisit this choice if server-only features become necessary.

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
| type | paper, answer-key or notes |
| q | Free text up to 120 characters |

The URL is read in the browser after hydration. The initial static page uses the default selection. Selectors combine with AND. Incompatible selections are dropped, malformed filter values produce a notice and unknown keys are ignored. Clear all returns to the base route. Back and forward restore filters. Successive keystrokes within a search edit replace the current history entry.

Search checks case-insensitive word prefixes across metadata, including aliases, with all terms required. Before publication, subject suggestions match academic names and aliases. Document-only queries may return nothing. Results are deduplicated by ID, ordered by descending year then ID and displayed 24 at a time. Filtering scans the local manifest. Benchmark representative volumes and split manifests by board or grade before shipping a large catalogue.

### Resource integration

- **M3** — Pass ResourceCard an actions callback receiving the stable ID. resolveDocument returns an opaque document reference only for available records. Resolve that reference in the viewer layer. Pending, missing or unavailable files have no actions.
- **M4** — Populate the typed resources array in src/catalogue/resources.ts or replace it with a generated manifest. Supply a unique ID, slug, title, board, class, applicable streams (empty for all), subject, exam, numeric year, separate session, medium, type, status, source, licence, added and updated ISO dates. Use documentRef and answerKeyId when applicable. Validate uniqueness, taxonomy, rights, references and dates before publication. Everything bundled into this client is public. Keep private storage credentials and restricted records out of it.
- **M5** — Preserve query strings on static hosts and serve the same question-papers HTML for every selection. Follow the export notes above. Rebuild when the manifest or year options change.

### Optional browser checks

After building, run `npm start -- -H 127.0.0.1`. In another terminal with a compatible local Chromium binary, run the following from the project root. QA packages are isolated from project dependencies.

```sh
QA_DIR=$(mktemp -d)
npm install --prefix "$QA_DIR" playwright-core@1.66.1 axe-core@4.14.1
NODE_PATH="$QA_DIR/node_modules" CHROMIUM=/path/to/chromium SCREENSHOTS="$QA_DIR/images" node tests/browser.mjs
```

This checks six viewport widths, class navigation, search, combined filters, invalid links, refresh and history. Axe checks the commerce and filtered views at 360 and 1440 pixels. Browser checks are separate from the existing CI workflow.
