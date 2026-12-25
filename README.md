# Ananthu Study

Learn Smarter. Prepare Better. Achieve More.

A mobile-first exam preparation library starting with Kerala SSLC, Plus One and Plus Two. The long-term aim is to support more boards across India.

## Milestone 1.1

The homepage, question papers, study resources, about and contact pages explain the planned collection. Class links highlight the corresponding collection on the question papers page. No papers, downloads, database or contact form are live.

## Local development

Use Node.js 24 and npm. From the repository root, run `npm ci`, then `npm run dev`. Open [localhost](http://localhost:3000). No credentials are required.

| Command | Purpose |
| --- | --- |
| npm run lint | Check Next.js and React conventions |
| npm run typecheck | Generate route types and check TypeScript |
| npm test | Check navigation destinations, metadata and class order with Node's test runner |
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

Next, verify redistribution rights and metadata for a small pilot collection, then add subject and year browsing, accessible PDF viewing and downloads. Add checked solutions, study notes and a verified contact channel as they become available.

## Visual review

| Page | Desktop | Mobile |
| --- | --- | --- |
| Home | [1440px](docs/1440.jpg) | [360px](docs/360.jpg) |
| Question papers | [1440px](docs/1440-question-papers.jpg) | [360px](docs/360-question-papers.jpg) |
| Study resources | [1440px](docs/1440-resources.jpg) | [360px](docs/360-resources.jpg) |

The header, footer and browser icon share the same SVG in `src/app/icon.svg`. The global stylesheet defines the colour, typography, spacing and shape tokens. For menu QA, test Escape, clicking outside, tabbing out and resizing to desktop. Check the 404 recovery link and the focus outline on class links.

## Static hosting assessment

The standard Next.js build remains the default. A separate Node 24 trial with Next.js 16.5.3 produced all five HTML pages, 404.html, robots.txt and sitemap.xml. For a future static-only host, set `output: "export"` in Next config and declare `export const dynamic = "force-static"` in both src/app/robots.ts and src/app/sitemap.ts. Without these declarations the export trial failed on the metadata routes. Run `npx next build --webpack` and inspect the out directory. Configure the host to resolve extensionless URLs to HTML and serve the custom 404 with the correct status. Rebuild whenever the origin or catalogue changes. Revisit this choice if server-only features become necessary.
