# Scribe

Scribe is a small Mac helper. Do a task once. Scribe records your clicks, typing, and screenshots. An AI you choose writes short step descriptions. Check the recipe, then run it again with one click or with new values.

Scribe is local first. Recipes, screenshots, and run history stay in `~/Library/Application Support/Scribe/`. Only the selected AI endpoint receives a step's screenshots and action. There is no account, no sync, and no background service.

## Run Scribe

Use Python 3.11 or newer on a Mac. In Terminal, go to the `scribe` folder:

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

The dashboard opens at http://127.0.0.1:8765. Keep Terminal open. Press Control+C to exit. On the next start, activate `.venv` again and run `python app.py`. To run only the offline tests, use `python app.py selftest`.

## Set up

1. Give Terminal or Python permission in **System Settings > Privacy & Security > Accessibility** and **System Settings > Privacy & Security > Screen Recording**. Restart Terminal and Scribe if macOS asks. Check both green ticks in the Setup panel.
2. In **Settings**, pick local Ollama (`http://localhost:11434/v1`, such as `qwen2.5vl`), LM Studio, or any OpenAI-compatible endpoint. Use a vision model. For a cloud endpoint, use HTTPS and your own API key. Plain HTTP is accepted only for `localhost`, `127.0.0.1`, or `::1`. Select **Test connection**, then **Save settings**. Without AI, Scribe saves simple descriptions such as "Click at 412, 208"; you can edit them.
3. Open the target app on the main display. Select **Record a new task**, enter a name, and wait for the countdown. Or press **F9** in the target app. Do the task. Press **F9** to stop. The recipe saves immediately with simple descriptions. AI descriptions then run in the background for up to 30 seconds; select **Cancel AI descriptions** or press **F9** to edit the simple descriptions right away.
4. Select **Make variable** on text that changes and give it a name. Save. Set the starting screen, window positions, and display scale as they were during recording. Select **Run**, enter values, and start.

## Shortcuts and focus

| Action | Shortcut |
|---|---|
| Start or stop recording | F9 |
| Pause or resume recording | Shift+Command+P |
| Stop a run | F12, or Shift+Command+. |

When you start from the dashboard, Scribe hides the browser and brings it back when recording stops or a run needs you. If macOS asks to let Terminal (or Python) control System Events, click OK; Scribe uses it only to hide and show the dashboard browser. If you use a Chromium-based browser for both the dashboard and the task, use a separate browser or profile.

A run checks the screen before each step. If the screen changed too much (tolerance is in Settings, default 12), Scribe pauses, brings the dashboard forward, and shows the expected and current screens. Select **Continue**, **Skip**, or **Stop**, or wait two minutes for it to stop. You can add Wait steps in the editor for slow dialogs. Always check a recipe before you run it.

## Safety

Scribe records clicks, scrolling, keys, typed text, and main-screen images during a recording. **Pause before entering private information** with the Pause button or Shift+Command+P. Bringing the Scribe dashboard tab to the front while recording also pauses it automatically. Hide private information before you resume. Scribe does not detect private fields for you. Use sample values when recording. If you mark a variable secret later, Scribe hides its value in the run form and history as `***`, but it cannot remove text already in screenshots, an AI request, or the recipe's saved text. Edit or delete those steps and screenshots.

After Stop, the recipe is saved at once with fallback descriptions. AI annotation runs in the background for a limited time and can be cancelled; while it runs, Scribe sends each step's before and after images and raw action to the AI endpoint selected in Settings one step at a time. **Load models** and **Test connection** also contact that endpoint. A local endpoint keeps this data on your Mac; non-local endpoints must use HTTPS. The API key is stored in `settings.json` with file mode `0600` in the data folder. Scribe turns off proxy use and redirects for AI requests.

Replay moves your mouse and sends keys and clicks. It can change files or type into the wrong window. Press **F12** (or Shift+Command+.) to stop. Use Fn with function keys if needed. Non-ASCII text uses the Mac clipboard to paste and stays on the clipboard afterward. Secret values are kept in memory only and shown as `***` in run records. Logs do not include typed values.

Data is in `~/Library/Application Support/Scribe/` unless you set `SCRIBE_HOME`. To delete all local data, quit Scribe and delete that folder. Deleting one recipe removes its screenshots; its past run records stay in History.

## Launch page

The public launch page is live at **https://scribe-b21pjs-preview.freebuff.site**. Scribe launches on Product Hunt on **December 18, 2026** at 12:01 AM PT (08:01 UTC). The Product Hunt listing kit, gallery images, and scheduling steps are in [`launch/`](launch/README.md).

![Scribe launch hero](https://scribe-b21pjs-preview.freebuff.site/assets/og.png)
