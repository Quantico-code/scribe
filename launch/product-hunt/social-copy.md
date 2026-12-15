# Social copy — Scribe launch, December 18, 2026

Posts already use the live landing URL `https://scribe-b21pjs-preview.freebuff.site` (update it if you attach a custom domain). Replace `[PH_URL]` with the scheduled Product Hunt listing URL after you submit. Assets: `gallery-01-hero.png`, `gallery-02-editor.png`, `og-1200x630.png`.

## X / Twitter (one post, under 280 characters)

```text
Launching Dec 18 on @ProductHunt: Scribe.

Record once, edit the recipe, replay with new values. Recipes + screenshots stored locally; only step images sent to your AI leave your Mac. Pauses if screen changes.

Free & open source
https://scribe-b21pjs-preview.freebuff.site
```

## X / Twitter thread (optional)

```text
1/ Repetitive Mac admin should not mean brittle macros or handing your screen to a cloud bot. I built Scribe: record a task once, review the steps, replay with new values. Launching Dec 18 on @ProductHunt. https://scribe-b21pjs-preview.freebuff.site

2/ Scribe captures clicks, typing, scrolls and shortcuts with before/after screenshots. Any vision model you choose (Ollama, LM Studio, OpenAI-compatible BYOK) writes a short step description. No AI? Editable fallback steps still save.

3/ Turn values into variables like {{file_name}}. Secrets use password fields, stay in memory and show as *** in history. Pause with Shift+Cmd+P closes input listeners and stops screenshots completely.

4/ Before each replay step, Scribe checks the screen. If it changed, the run pauses with a side-by-side comparison. Continue, Skip, or Stop. F12 stops any run. Recipes and screenshots are stored in ~/Library/Application Support/Scribe; only step images you send to your chosen AI leave your Mac.

5/ Scribe is free and open source for macOS. Bring a task you repeat every week and tell me what breaks. [PH_URL]
```

## LinkedIn

```text
I'm launching Scribe on Product Hunt on December 18.

Scribe records one run-through of a repetitive Mac task, turns it into an editable recipe with plain-English steps, before/after screenshots and variables, then replays it with new values.

Three choices shaped it:
• Local-first storage: recipes and screenshots are stored on your Mac; only step images go to the AI endpoint you choose. No account, no sync, no background service.
• Your AI, your call: local Ollama, LM Studio, or your own OpenAI-compatible key. No AI reachable? Editable fallback steps still save.
• Guardrails before speed: if the screen looks different before a step, Scribe pauses with a side-by-side comparison and asks whether to Continue, Skip, or Stop.

It is free, open source, and requires macOS with Python 3.11+.

See how it works: https://scribe-b21pjs-preview.freebuff.site
Support the launch on Product Hunt: [PH_URL]

I'd love feedback from anyone who automates Mac admin: what task would you try first?
```

## Short community / DM message

```text
Hey — I'm launching Scribe on Product Hunt on Dec 18. It records a Mac task once, turns it into an editable plain-English recipe, and replays it with new values. Recipes and screenshots are stored locally; only step images you send to your AI leave your Mac. It pauses for a side-by-side check if the screen changes. Free and open source. If it looks useful, here's the page: [PH_URL] — honest feedback welcome.
```

## Hacker News "Show HN" (post only if you can stay to answer technical questions)

Title: `Show HN: Scribe – Record a Mac task once, replay it with new values`

Body:
```text
I built Scribe because repetitive Mac tasks are easy to do by hand but awkward to automate without brittle coordinates or a cloud account.

It records clicks, typing, scrolls and shortcuts with before/after screenshots, stores recipes/screenshots locally (Python/FastAPI + plain HTML/CSS/JS), optionally sends one step at a time to a vision model for a plain-English description, and replays with variables. Screenshots are skipped while paused, and a screen fingerprint check pauses the run for Continue/Skip/Stop if the screen changed.

Source: https://github.com/Quantico-code/scribe
Page: https://scribe-b21pjs-preview.freebuff.site

Known limits: macOS main display only, needs Python 3.11+ and Accessibility + Screen Recording permissions. I'd value feedback on the replay guardrails and the capture model.
```
