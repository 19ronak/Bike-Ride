# 🏍️ Bike Ride

A 2D pixel-style bike racing and traffic-dodging game built with Python and Pygame CE. This browser-ready version is packaged with Pygbag. The original desktop edition used OpenCV and NumPy; they are not dependencies of this Pygame CE web project.

## 🎮 Features

- 2D pixel-art-style graphics
- 4-lane road
- Random traffic with cars coming from different lanes
- Keyboard bike controls
- On-screen A/D/W/S touch buttons for phone and tablet play
- Mouse-controlled menus
- Bike speed system
- Score system
- High-score tracking
- Last-score tracking
- Unlockable bike skins
- Steering sensitivity settings
- Anti-camping system
- Traffic spacing safeguards
- Crash, restart, and menu systems
- Browser-ready Pygbag build
- Exit clears saved data and requests tab closure

## 🏆 Bike Skins

### Skin 1 — NORMAL
The default bike skin.

### Skin 2 — STEEL
Unlocks after **120 car dodges**.

### Skin 3 — NEON
Unlocks after **400 car dodges**.

## 🎮 Controls

| Key | Action |
| --- | --- |
| A / ← / `A <` | Move left |
| D / → / `D >` | Move right |
| W / ↑ / `W +` | Increase speed |
| S / ↓ / `S -` | Decrease speed |
| R | Restart after a crash |
| B | Return to the menu after a crash, or leave gameplay for the menu |
| Esc | Return to the menu while playing; from a menu, exit |

The four on-screen buttons appear beside the road during a ride. Tap **A <** or **D >** to steer; hold either to keep moving. Tap **W +** or **S -** to change speed by one level; holding repeats the speed change. Keyboard controls remain available. Mouse clicks navigate the menus and settings.

## ⚙️ Settings

Steering sensitivity can be adjusted from **5 to 60**. The settings menu also includes an option to reset saved progress.

## 🛠️ Technologies

- Python 3.12
- Pygame CE 2.5.8
- Pygbag 0.9.3

The original desktop edition used OpenCV and NumPy. The browser version uses Pygame CE and does not need OpenCV or NumPy.

## ▶️ Installation

Install the required packages:

```sh
pip install -r requirements.txt
```

Run the desktop game:

```sh
python main.py
```

Run the browser preview locally:

```sh
python -m pygbag .
```

## 🌐 GitHub Pages

The generated browser game is in the `docs/` folder. To publish it, open the GitHub repository's **Settings → Pages**, choose **Deploy from a branch**, select the `main` branch and the `/docs` folder, then save. Wait for GitHub Pages to finish deploying before sharing the URL.

To rebuild the browser bundle after changing `main.py`:

```sh
python -m pygbag --build --title "Bike Ride: Pixel Highway" .
cp -a build/web/. docs/
touch docs/.nojekyll
```

## 💾 Save Data and Exit

Desktop progress uses the original five-line `game_data.txt` save format. Browser progress is stored locally in the browser when Pygbag's storage bridge is available; it is not shared between devices. Choosing **Exit** clears saved progress before requesting tab closure. Browsers can block programmatic tab closing, in which case close the tab manually.
