# Bike Ride — Pixel Highway

A browser-native 2D bike racing game ported from the supplied Python/OpenCV/Pygame project. The playable web version uses only HTML5 Canvas, CSS, and vanilla JavaScript, so it runs directly in Chrome and deploys to Vercel as a static site.

## Features

- Four-lane pixel highway with procedurally drawn road, grass, bikes, and traffic
- Keyboard controls: `A` / `←` steer left, `D` / `→` steer right, `W` / `↑` speed up, `S` / `↓` slow down
- `R` restarts after a crash; `B` returns to the menu; `Esc` returns to the menu or exits
- Mouse/pointer menus, bike skins, steering sensitivity, reset-progress confirmation
- High score, last score, unlocked skins, and total dodges saved in browser `localStorage`
- No Python, OpenCV, Pygame, npm, or build step required for the web version

## Run locally in Chrome

From the project root, start any static HTTP server. Python is already enough:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000> in Chrome. Opening `index.html` directly may work, but using HTTP is recommended because it matches hosting behavior.

## Deploy to Vercel

### Vercel dashboard

1. Import this folder or its GitHub repository into Vercel.
2. Select **Other** / static deployment when prompted.
3. Leave **Build Command** empty.
4. Leave **Output Directory** as `.`.
5. Deploy.

### Vercel CLI

```bash
npm i -g vercel
vercel --prod
```

`vercel.json` is included and explicitly configures the site as a static deployment with SPA-style fallback routing.

## Project layout

- `index.html` — browser entry point
- `game.js` — complete Canvas game implementation
- `styles.css` — responsive, crisp pixel-canvas presentation
- `vercel.json` — Vercel static-host configuration
- `main.py`, `requirements.txt`, `game_data.txt` — original Python/Pygame source and data retained for reference
- `docs/` — original Pygbag build retained as a legacy artifact

## Note about saves

Progress is stored per browser/device in `localStorage`; it is not uploaded to a server and will not automatically transfer between browsers.
