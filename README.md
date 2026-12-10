# Bike Ride: Pixel Highway

A 2D pixel-style bike racing and traffic-dodging game built with Python, Pygame CE, and Pygbag. The browser build is static and can be hosted from `docs/` on GitHub Pages or Vercel. The original desktop edition's OpenCV and NumPy dependencies are not used by this browser-ready project.

## Features

- Four-lane highway with randomized traffic and spacing safeguards
- Blue, Pink, and Orange bikes, with unlockable Pink and Orange skins
- Keyboard, mouse, and touch controls
- Responsive portrait and landscape layouts, plus resizable desktop play
- Scoring, best score, last score, anti-camping traffic, crash and restart flow
- Steering sensitivity settings and reset-data confirmation
- Browser save data in localStorage when the Pygbag storage bridge is available
- Startup loader with a first-frame hide callback, a 90-second failure message, and a reload action
- Optional fullscreen control when supported by the browser

Pink unlocks after 120 dodges. Orange unlocks after 400 dodges.

## Controls

| Input | Action |
| --- | --- |
| A / Left Arrow / A `<` | Steer left |
| D / Right Arrow / D `>` | Steer right |
| W / Up Arrow / W `+` | Increase speed |
| S / Down Arrow / S `-` | Decrease speed |
| R | Restart after a crash |
| B | Return to menu |
| Esc | Return to menu while riding; exit from a menu |
| Touch controls | Tap or hold the on-screen buttons |
| Fullscreen icon | Toggle fullscreen when supported |

On touchscreens, held controls stop on release. The settings slider can be dragged with a finger. Opposing left/right or accelerate/brake inputs cancel each other.

## Install and run on desktop

Use Python 3.12. Install the pinned dependencies and start the game:

```powershell
python -m pip install -r requirements.txt
python main.py
```

## Rebuild the browser files

The build helper runs the pinned Pygbag build, disables the unnecessary media-gesture gate, adds bounded loader errors and mobile page styling, and copies the complete browser output into `docs/`.

```powershell
python build_web.py
```

The build helper expects `pygame-ce==2.5.8` and `pygbag==0.9.3`, which are listed in `requirements.txt`. It builds with Python 3.12 and refreshes `docs/.nojekyll`, `index.html`, the TAR.GZ runtime archive, the APK, and the favicon.

## Publish with GitHub Pages

In the GitHub repository, open **Settings → Pages**, choose **Deploy from a branch**, select `main` and `/docs`, then save. Wait for GitHub Pages to finish deploying before sharing the URL.

## Publish with Vercel

Connect the GitHub repository to Vercel and set these project options under **Settings → Build and Deployment**:

- **Root Directory:** `docs`
- **Framework Preset:** `Other`
- **Build Command:** enable Override and leave it blank
- **Output Directory:** `.` (the project root inside `docs`)
- **Install Command:** leave blank / None

Redeploy after saving. Do not set the Output Directory to `docs` again; the Root Directory is already `docs`. Vercel should serve `docs/index.html` and the adjacent TAR.GZ, APK, and favicon as static files. Do not use the repository root as a Python app: `main.py` is the Pygame game source, not a Vercel web-function entrypoint.

## Save data and exit

Desktop progress uses `game_data.txt`. Browser progress is stored locally in the current browser/device when Pygbag storage is available; it is not shared across devices. **Exit** clears saved progress before asking the browser to close the tab. Browsers may block programmatic tab closure, in which case close the tab manually.

## Project files

- `main.py` — desktop/browser game source
- `build_web.py` — repeatable browser build and loader patch step
- `requirements.txt` — pinned Pygame CE and Pygbag versions
- `docs/` — complete static browser deployment output
