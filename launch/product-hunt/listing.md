# Scribe — Product Hunt listing kit

Everything below is ready to paste into Product Hunt. The listing itself must be submitted and scheduled from a logged-in personal Product Hunt account; there is no Product Hunt integration for this workspace.

## Listing fields

| Field | Value | Limit | Length |
|---|---|---|---|
| Product name | `Scribe` | 40 | 6 |
| Tagline | `Record a Mac task once. Replay it with new values.` | 60 | 50 |
| Description | See below | 500 | 495 |
| Pricing | Free / Open source (optional AI provider costs are paid by the user) | — | — |
| Launch tags (1–3) | `Productivity`, `Mac`, `Open Source` | 3 max | 3 |
| Alternate tags | `Artificial Intelligence`, `Developer Tools`, `Task Automation` | — | — |
| Category / role | Maker (Lucas Owen) | — | — |
| Website | `https://scribe-b21pjs-preview.freebuff.site` (update if you attach a custom domain) | — | — |
| GitHub | `https://github.com/Quantico-code/scribe` | — | — |

### Description (495 / 500 characters)

```text
Record a repetitive Mac task once. Scribe turns it into an editable recipe with plain-English steps, before/after screenshots, and variables you fill in on replay. Mask secrets. If a screen looks different, Scribe pauses with a side-by-side comparison before acting. Recipes and screenshots are stored on your Mac. Only step images you send to your AI leave it. Use local Ollama, LM Studio, or your own OpenAI-compatible key; without AI, fallback steps still save. Free, open source, no account.
```

## Media

Upload in this order.

### Logo
- File: `logo-240.png`
- Size: 240 × 240 PNG, under 2 MB.

### Gallery (1270 × 760 PNG, upload in this order)

1. `gallery-01-hero.png` — **Show Scribe once. It runs the rest.**
   Caption: *Turn a repetitive Mac task into a reusable recipe.*
2. `gallery-02-editor.png` — **Steps you can read, change, and reuse.**
   Caption: *Edit AI-written descriptions, make variables, insert waits, and tweak any step.*
3. `gallery-03-privacy.png` — **Your screen is yours.**
   Caption: *Saved on your Mac. Only one step's images go to your chosen AI endpoint.*
4. `gallery-04-guard.png` — **If the screen changes, Scribe stops and asks.**
   Caption: *Compare expected and current screens before anything is clicked. Continue, Skip, or Stop.*

### Social / Open Graph
- File: `og-1200x630.png` (also deployed at `/assets/og.png` on the landing site).

## First comment (maker comment)

Paste as the first comment immediately after scheduling or when the listing goes live. Update the landing URL if you attach a custom domain.

```text
Hi Product Hunt — I'm Lucas, the maker of Scribe.

Scribe started with a simple frustration: the Mac tasks I repeat every week are easy for me to do, but painful to automate. Macros break when a window moves. Cloud automation tools want an account and a lot of access. And most of the time the task is just: click here, type this, save that, rename it, send it.

Scribe takes a different route.

You run the task once. Scribe records your clicks, typing, scrolls and shortcuts, and saves a before-and-after screenshot for each step. When you stop recording, the recipe saves immediately with simple descriptions. Then your chosen vision model (local Ollama, LM Studio, or an HTTPS OpenAI-compatible endpoint with your own key) writes short, plain-English descriptions in the background; you can cancel and edit the simple ones right away. If no AI is reachable, Scribe still saves editable fallback steps so you are never stuck.

Then you review the recipe like a checklist. Rename steps. Delete what you do not need. Insert waits. Turn values that change — a file name, an amount, an email address — into variables. Mark a variable secret and it uses a password field, stays in memory, and shows as *** in run history.

Replay with new values is where the guardrails matter. Before every step, Scribe compares a quick screen fingerprint with the recorded screen. If something shifted, a dialog appeared, or the page looks different, it pauses the run, brings the dashboard forward, and shows both screens side by side. You decide: Continue, Skip, or Stop. You can stop any run with F12 or Shift+Command+., and recording stops with F9.

A few things I cared about while building it:

- Local-first by default. Recipes, screenshots, settings and the last 50 runs live in ~/Library/Application Support/Scribe/ (or SCRIBE_HOME). No account, no sync, no background service, no autostart.
- Real pause. Shift+Command+P closes the input listeners and stops taking screenshots. Bringing the Scribe tab to the front mid-recording also pauses recording automatically.
- Privacy around AI. Only one step goes to your endpoint at a time: the before image, the after image and the raw action. Nothing else. Non-local endpoints must use HTTPS.
- Honest limits. Scribe is a local macOS tool for the main display. It needs Python 3.11+ and Accessibility + Screen Recording permissions. It is free and open source.

It is early, and I would love blunt feedback: which Mac task would you try first, and what would make you trust a replay enough to leave it running? I will be around all day to answer questions.

Code and setup: https://github.com/Quantico-code/scribe
Launch page: https://scribe-b21pjs-preview.freebuff.site
```

## Scheduling facts (December 18, 2026)

- Product Hunt launches go live at **12:01 AM Pacific Time** and run for that day.
- December 18, 2026, 12:01 AM PST = **08:01 UTC** = **08:01 GMT** (UK) = **3:01 AM EST**.
- Scheduling is available from the next day up to 30 days ahead. On December 15, December 18 is inside that window.
- The landing page countdown targets `2026-12-18T08:01:00Z` (see `launch/site/public/launch.js`).

## Manual submit + schedule steps

1. Sign in to your verified personal Product Hunt account.
2. Open the **Submit** flow and choose **New product**.
3. Paste the deployed landing site URL as the product URL.
4. Enter the name, tagline, description, pricing, and 1–3 tags from the table above.
5. Upload `logo-240.png` and the four gallery images in order. Check that the first image is the hero.
6. Set your role to **Maker** and confirm your profile is linked.
7. Choose **Schedule** for **December 18, 2026**. Confirm Product Hunt displays **12:01 AM Pacific Time (PT)**. If it shows a different timezone, fix it before confirming.
8. Add the first comment now if the scheduler allows it; otherwise save it ready to paste the moment the listing goes live.
9. After scheduling, open the listing preview and verify the logo, gallery order, links, and copy.
10. Copy the scheduled listing URL into `productHuntUrl` in `launch/site/public/launch.js`, redeploy the landing site, and verify the launch buttons now open the listing.
11. Set a reminder for 08:00 UTC on December 18 to check the listing is live, then post first comment, social posts, and reply to comments all day.

## Fields that cannot be filled automatically

- Product Hunt account login and identity verification.
- Product Hunt's own hosted listing (logo/gallery upload, scheduling, maker comment).
- The final live listing URL, which only exists after you submit.
