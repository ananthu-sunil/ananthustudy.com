# Ananthu Study

Learn Smarter. Prepare Better. Achieve More.

A mobile-first exam preparation library starting with Kerala SSLC, Plus One and Plus Two. The long-term aim is to support more boards across India.

## Milestone 1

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

The pull request workflow runs installation and all four checks on changes targeting main. For manual QA, check each route at 360px and desktop widths, open and close navigation with Escape, and follow all three class links.

## Structure

- `src/app` contains Next.js App Router pages, shared layout, Tailwind CSS styles, robots rules and sitemap.
- `src/data.ts` holds navigation, academic categories and SEO helpers.
- `src/sections.tsx` and `src/illustration.tsx` render shared React content and original SVG artwork on the server.
- `src/nav.tsx` manages the responsive menu. Lucide provides icons and Fontsource bundles Manrope locally.
- `site.test.mjs` contains automated checks.

## Release planning

No deployment is configured. Before a future release, set SITE_URL to the confirmed absolute HTTPS origin in the build environment and rebuild. Without it, robots disallows crawling, the sitemap has no entries and canonical links are omitted. Use a Next.js-compatible free host after checking usage limits.

Next, verify redistribution rights and metadata for a small pilot collection, then add subject and year browsing, accessible PDF viewing and downloads. Add checked solutions, study notes and a verified contact channel as they become available.
