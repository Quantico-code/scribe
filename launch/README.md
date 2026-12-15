# Scribe launch materials

Scribe launches on Product Hunt on **December 18, 2026**. The launch goes live at 12:01 AM Pacific Time = **08:01 UTC**.

## Live launch page

- Public URL: **https://scribe-b21pjs-preview.freebuff.site**
- Hosting: Freebuff Sites project `Scribe` (site ID in [`site/site-id.txt`](site/site-id.txt)), preview environment published.
- Source: [`site/public/`](site/public/) plus [`site/worker.js`](site/worker.js) and [`site/manifest.json`](site/manifest.json).
- The static page has no cookies, analytics, external fonts, or third-party requests. The worker adds a strict Content Security Policy and security headers.

### What the page includes

- Hero with the countdown to `2026-12-18T08:01:00Z` and a product mockup.
- How it works: Record → Review → Replay.
- Feature bento: screen guard, real pause, bring-your-own AI, variables and secrets, local data folder.
- Privacy diagram, FAQ, and a launch section with a second countdown.
- `launch.js` holds the editable settings:

```js
const SCRIBE_LAUNCH = {
  githubUrl: 'https://github.com/Quantico-code/scribe',
  productHuntUrl: '',            // paste the scheduled Product Hunt URL here
  launchIso: '2026-12-18T08:01:00Z'
};
```

While `productHuntUrl` is empty, the launch badges scroll to the launch section and the extra Product Hunt button stays hidden. After the countdown ends with no listing URL, the page shows launch-day text but does not claim Scribe is live. Once you paste the scheduled listing URL and redeploy, the badges and button open the listing and the live state activates.

### Redeploy the site

The site is a static Worker. From the workspace root, deploy `site/manifest.json` with a new request ID:

```text
sites deploy  siteId=<id from site/site-id.txt>  environment=preview  manifestPath=scribe/launch/site/manifest.json  requestId=<new uuid>
```

After you change `launch.js`, deploy again and check the preview URL. Production is not published. Preview URLs are public; publish production only if you want the shorter `scribe-b21pjs.freebuff.site` address.

## Product Hunt listing kit

Everything Product Hunt needs is in [`product-hunt/`](product-hunt/):

| File | Purpose |
|---|---|
| [`product-hunt/listing.md`](product-hunt/listing.md) | Exact name, tagline, description, tags, pricing, media order, first comment, scheduling facts, and submit steps |
| [`product-hunt/launch-checklist.md`](product-hunt/launch-checklist.md) | Checklist for December 15–18 and launch day |
| [`product-hunt/social-copy.md`](product-hunt/social-copy.md) | X post and thread, LinkedIn post, DM copy, Show HN draft |
| `product-hunt/logo-240.png` | 240×240 profile/listing logo (in the repo, workspace, and on the live site) |
| `product-hunt/gallery-01-hero.png` | Gallery 1 — hero and product mockup, 1270×760 (in the repo and workspace; upload to Product Hunt) |
| `product-hunt/gallery-02-editor.png` | Gallery 2 — editable recipe steps, 1270×760 (in the repo and workspace; upload to Product Hunt) |
| `product-hunt/gallery-03-privacy.png` | Gallery 3 — privacy and data flow, 1270×760 (in the repo and workspace; upload to Product Hunt) |
| `product-hunt/gallery-04-guard.png` | Gallery 4 — screen guard and reliable stop, 1270×760 (in the repo and workspace; upload to Product Hunt) |
| `product-hunt/og-1200x630.png` | Open Graph / social share card; deployed as https://scribe-b21pjs-preview.freebuff.site/assets/og.png |

The PNG media in `product-hunt/` are stored in this repo. The landing site serves the logo and share card (`/assets/logo-240.png`, `/assets/og.png`), but not the gallery PNGs; upload those from `product-hunt/` to Product Hunt. The artboard source (`launch/gallery/`) is included so you can regenerate the gallery images.

### Character limits checked

- Name: `Scribe` — 6 / 40
- Tagline: `Record a Mac task once. Replay it with new values.` — 50 / 60
- Description: 495 / 500
- Launch tags: 3 (limit is 1–3)
- First comment: under 5,000 characters

### Artboard source

The workspace folder `launch/gallery/` holds the HTML/CSS artboards used to render the gallery and OG images. To regenerate them, serve the `launch/` folder on `127.0.0.1:8791` and open `/gallery/?slide=hero`, `editor`, `privacy`, `guard`, or `og` at 1280×720.

## What still needs your Product Hunt account

Product Hunt has no integration in this workspace. The hosted listing, logo and gallery upload, scheduling for December 18 at 12:01 AM PT, and publishing the maker comment must be done from your logged-in personal Product Hunt account. Follow [`product-hunt/listing.md`](product-hunt/listing.md). After scheduling, copy the listing URL into `productHuntUrl` in `launch/site/public/launch.js` and redeploy so the launch page points to it.
