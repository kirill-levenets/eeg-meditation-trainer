# Demo Video and Screenshots

The landing page's demo videos (English and Ukrainian) and its screenshots come from the real desktop app, driven by scripts on a virtual phone-sized screen: nothing in them is redrawn.
After a UI change they are re-rendered, not re-staged.

## What you need

- Linux with `Xvfb` and `ffmpeg` (built with `libx264` and `libwebp`)
- The repo's virtual environment (`requirements_dev.txt`); `EEG_PYTHON` names its interpreter when it isn't `venv/` in this tree (in a worktree, for example)
- Optional: `EEG_VIDEO_WRAP`, a command each app run and the assembly run under, such as a memory cap (the assembly peaks at about 1.4 GB)

## Render

```bash
tools/video/render.sh en ~/demo-video/en   # or: ua ~/demo-video/ua
```

It renders one language, step by step, each step into its own folder under the root folder given (about 10 minutes in all):

| Step | Script | What it makes |
|------|--------|---------------|
| `cards` | `cards.py` | The title, headset and closing cards, as stills |
| `demo_db` | `demo_db.py` | The demo database: one profile, about six weeks of sessions, recorded through the app's own session path |
| `s3_connect` | `scene_connect.py` | First start: a profile, Start finding and connecting the headset, Settings › Device |
| `s5_tour` | `scene_tour.py` | The three tabs, then Settings' sections one by one |
| `s6_setup` | `scene_setup.py` | The session length, Settings › Threshold and Settings › Audio |
| `s7_session` | `scene_session.py` | A session: the score, the threshold line, Mark, Pause, Stop and the end card |
| `s8_history` | `scene_history.py` | History some weeks on (on the demo database), and one session opened |
| `assemble` | `assemble.py` | `final/demo_<lang>.mp4` |
| `site` | | Copies the video, the poster and the headset card into `site/`; for English, also takes the page's screenshots (`scene_shots.py`) |

`render.sh en ROOT s6_setup` starts at a step and runs every step after it.
The scenes from `s3_connect` to `s7_session` each start on the database the one before left (its `end.db`), so a change to one scene re-renders from it on; `s8_history` and the screenshots start on the demo database.
The app's screens are in English in both videos, so one set of screenshots serves both pages.

## How a scene runs

- `run_scene.sh SCRIPT OUT [DB]` starts a virtual screen (Xvfb) of 1080×2344 at the phone's 2.75 px per dp and runs the script with a scratch home, Kivy home and data folder under `OUT/run`, never the user's own (`guard.py` refuses anything else).
  It records the screen (ffmpeg at 30 fps), the app's sound (SDL's disk audio driver: the host's audio server is never touched) and the scene's timeline (`events.jsonl`); `NO_RECORD=1` records nothing.
- `scene.py` is what every scene shares: the drawn cursor that glides to each control, real touch events at its point, the bubbles anchored to a widget, and the timeline the assembly cuts by.
- `demo_link.py` replaces only the Bluetooth link with a simulated MindWave: Start's scan, the connection and everything above them are the app's own code.
- `texts.py` holds every bubble's and card's text in English and Ukrainian (`EEG_VIDEO_LANG`); a text missing in the language rendered fails the scene.
- `demo_db.py` is seeded: one seed gives the same sessions (`tests/test_demo_db.py`); the dates count back from the day it runs.
- `assemble.py` fades each clip through black, mixes generated music with the app's sound under it, and encodes 720 px H.264 that keeps only the frames that change, with AAC sound.
- `scene_inspect.py` is not a render step: it dumps each Settings section's texts and a screenshot, for writing bubbles from what the screen holds.

## Publish

The videos are never committed: a re-recording would add its whole size to the history.
They are the files of the `demo-video` release, which the Pages workflow (`.github/workflows/pages.yml`) copies into the site when it deploys: on a push to master that changes `site/`, or run by hand.

The first time, in this order (the workflow fails without the release, and GitHub refuses the deploy until Pages is on):

```bash
gh release create demo-video --prerelease --title "Demo videos" --notes "The landing page's videos (tools/VIDEO.md)." \
  ROOT_EN/final/demo_en.mp4 ROOT_UA/final/demo_ua.mp4
gh api -X POST repos/kirill-levenets/eeg-meditation-trainer/pages -f build_type=workflow   # Settings › Pages › Source: GitHub Actions
gh repo edit --homepage https://kirill-levenets.github.io/eeg-meditation-trainer/
```

Then merge to master: the push deploys the page.
A hand run (`gh workflow run pages.yml`) needs the workflow on master, so it works only after that merge.

After a re-recording:

```bash
gh release upload demo-video ROOT/final/demo_en.mp4 --clobber
gh workflow run pages.yml
```

The `demo-video` release stays a pre-release: the page's download buttons link `releases/latest/download/`, and a pre-release never becomes the latest release.
The screenshots, posters and headset cards in `site/img/` are committed with the page; `site/video/` holds a local copy of the videos for previewing the page and is not committed.
The readme shows a screenshot that links to the page; a video in the readme can only be attached in GitHub's web editor (under 10 MB), and a re-recording replaces it there by hand.
