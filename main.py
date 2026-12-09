"""Bike-Ride — Pixel Highway browser-compatible Pygame CE port.

The original OpenCV game remains untouched. This file recreates its gameplay
rules and menus in Pygame CE for desktop testing and Pygbag packaging.
"""

import asyncio
import json
import math
import os
import random
import sys
import time

import pygame

try:  # Pygbag exposes the browser window through its platform module.
    import platform as browser_platform
except ImportError:  # Normal desktop Python.
    browser_platform = None

# ---------------------------------------------------------------------------
# Display and original-game constants
# ---------------------------------------------------------------------------
LOGICAL_WIDTH, LOGICAL_HEIGHT = 900, 700
FPS = 60
ROAD_LEFT, ROAD_RIGHT = 100, 800
ROAD_WIDTH = ROAD_RIGHT - ROAD_LEFT
LANE_COUNT = 4
LANE_WIDTH = ROAD_WIDTH // LANE_COUNT
PLAYER_Y = 570
SAVE_FILE = "game_data.txt"
SAVE_KEY = "bike_ride_pixel_highway_save_v1"

# Palette: the source used a blue-grey menu; the requested pixel-highway
# identity uses a dark brown menu with yellow pixel-inspired accents.
INK = (18, 16, 17)
BROWN = (37, 27, 22)
BROWN_LIGHT = (52, 39, 30)
PANEL = (39, 39, 39)
PANEL_HOVER = (57, 51, 39)
ROAD = (66, 66, 66)
ROAD_DARK = (51, 51, 51)
ROAD_SPECK = (75, 75, 75)
GRASS = (48, 103, 48)
GRASS_DARK = (34, 79, 36)
GRASS_LIGHT = (66, 124, 56)
YELLOW = (255, 211, 55)
WHITE = (241, 237, 225)
MUTED = (166, 158, 143)
RED = (222, 67, 58)
CYAN = (64, 209, 220)

SKINS = [
    {"name": "NORMAL", "body": (220, 80, 30), "dark": (130, 40, 15), "tank": (255, 120, 40), "accent": (255, 220, 180)},
    {"name": "STEEL", "body": (60, 90, 150), "dark": (35, 50, 90), "tank": (90, 120, 180), "accent": (150, 170, 210)},
    {"name": "NEON", "body": (210, 70, 220), "dark": (130, 30, 140), "tank": (240, 100, 245), "accent": (255, 190, 255)},
]
CAR_COLORS = [(30, 30, 220), (220, 60, 30), (30, 150, 220), (180, 60, 180), (40, 180, 180), (120, 120, 220), (190, 150, 40)]

pygame.init()
pygame.display.set_caption("BIKE RIDE — PIXEL HIGHWAY")
window = pygame.display.set_mode((LOGICAL_WIDTH, LOGICAL_HEIGHT), pygame.RESIZABLE)
canvas = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT))
clock = pygame.time.Clock()

# Use Pygame's bundled font so browser builds do not depend on system fonts.
def game_font(size):
    font = pygame.font.Font(None, size)
    font.set_bold(True)
    return font


FONT = game_font(29)
SMALL = game_font(22)
MEDIUM = game_font(35)
TITLE = game_font(68)
HUGE = game_font(50)

# ---------------------------------------------------------------------------
# Save data: preserve the original five-line format on desktop, use browser
# localStorage when Pygbag exposes it, and fall back safely when unavailable.
# ---------------------------------------------------------------------------
def browser_storage():
    try:
        if browser_platform is not None:
            win = getattr(browser_platform, "window", None)
            storage = getattr(win, "localStorage", None) if win else None
            if storage is not None:
                return storage
    except Exception:
        pass
    return None


def default_data():
    return {"high_score": 0, "total_dodged": 0, "last_score": 0, "sensitivity": 30, "selected_skin": 0}


def normalize_data(data):
    clean = default_data()
    for key in clean:
        try:
            clean[key] = int(data.get(key, clean[key]))
        except (TypeError, ValueError, AttributeError):
            pass
    clean["high_score"] = max(0, clean["high_score"])
    clean["total_dodged"] = max(0, clean["total_dodged"])
    clean["last_score"] = max(0, clean["last_score"])
    clean["sensitivity"] = max(5, min(60, clean["sensitivity"]))
    clean["selected_skin"] = max(0, min(2, clean["selected_skin"]))
    if clean["selected_skin"] == 1 and clean["total_dodged"] < 120:
        clean["selected_skin"] = 0
    if clean["selected_skin"] == 2 and clean["total_dodged"] < 400:
        clean["selected_skin"] = 0
    return clean


def load_data():
    storage = browser_storage()
    if storage is not None:
        try:
            raw = storage.getItem(SAVE_KEY)
            if raw:
                return normalize_data(json.loads(str(raw)))
        except Exception:
            pass
    try:
        with open(SAVE_FILE, "r", encoding="utf-8") as handle:
            lines = handle.read().splitlines()
        keys = ["high_score", "total_dodged", "last_score", "sensitivity", "selected_skin"]
        return normalize_data({key: int(lines[i]) for i, key in enumerate(keys) if i < len(lines)})
    except (OSError, ValueError, TypeError):
        return default_data()


def save_data():
    data = normalize_data(progress)
    progress.update(data)
    storage = browser_storage()
    if storage is not None:
        try:
            storage.setItem(SAVE_KEY, json.dumps(data))
            return
        except Exception:
            pass
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as handle:
            for key in ("high_score", "total_dodged", "last_score", "sensitivity", "selected_skin"):
                handle.write(f"{data[key]}\n")
    except OSError:
        # Browser builds may have no writable filesystem. Never crash gameplay.
        pass


progress = load_data()

# ---------------------------------------------------------------------------
# Game state
# ---------------------------------------------------------------------------
state = "menu"
running = True
player_x = ROAD_LEFT + 3 * LANE_WIDTH + LANE_WIDTH // 2
bike_speed = 5
score = 0
cars = []
spawn_countdown = 0.8
last_player_lane = 3
last_player_x = player_x
lane_stay_start = time.monotonic()
anti_camping_spawned = False
mouse_down = False
mouse_pos = (0, 0)
settings_dragging = False
mouse_control = None
speed_repeat_at = 0.0
touch_controls = {}
menu_message = "CLICK A BUTTON"


def lane_x(lane):
    return ROAD_LEFT + lane * LANE_WIDTH + LANE_WIDTH // 2


def player_lane():
    return max(0, min(3, int((player_x - ROAD_LEFT) / LANE_WIDTH)))


def reset_game():
    global player_x, bike_speed, score, cars, spawn_countdown
    global last_player_lane, last_player_x, lane_stay_start, anti_camping_spawned
    player_x = lane_x(3)
    bike_speed = 5
    score = 0
    cars = []
    spawn_countdown = random.uniform(0.4, 1.8)
    last_player_lane = 3
    last_player_x = player_x
    lane_stay_start = time.monotonic()
    anti_camping_spawned = False
    # Original game begins with a small, spaced-out traffic pattern.
    for _ in range(random.randint(3, 5)):
        for _attempt in range(50):
            car = create_car()
            if all(c["lane"] != car["lane"] or abs(c["y"] - car["y"]) >= 160 for c in cars):
                cars.append(car)
                break


def create_car(lane=None, y=None, speed=None, x=None):
    lane = random.randrange(LANE_COUNT) if lane is None else lane
    car_x = lane_x(lane) if x is None else max(ROAD_LEFT + 20, min(ROAD_RIGHT - 20, float(x)))
    return {"lane": lane, "x": car_x, "y": random.randint(-650, -100) if y is None else y,
            "speed": random.uniform(0.75, 1.25) if speed is None else speed,
            "color": random.choice(CAR_COLORS), "counted": False}


def spawn_position_is_clear(x, y, ignore=None):
    """Keep car sprites from starting on top of traffic, even near lane lines."""
    for other in cars:
        if other is ignore:
            continue
        if abs(other["x"] - x) < 43 and abs(other["y"] - y) < 100:
            return False
    return True


def safe_spawn_car():
    for _ in range(30):
        car = create_car()
        if spawn_position_is_clear(car["x"], car["y"]):
            return car
    return None


def separate_overlapping_cars():
    """Enforce a minimum following gap after movement so faster cars cannot overlap."""
    # Cars are grouped by horizontal sprite overlap, not just lane number. This
    # also covers a forced anti-camping car positioned directly on a lane line.
    ordered = sorted(cars, key=lambda car: car["y"], reverse=True)
    min_gap = 62
    for i, ahead in enumerate(ordered):
        for behind in ordered[i + 1:]:
            if abs(ahead["x"] - behind["x"]) < 43:
                # The car farther up-screen must remain at least min_gap behind
                # the car farther down-screen. Don't teleport it forward.
                if behind["y"] > ahead["y"]:
                    continue
                if ahead["y"] - behind["y"] < min_gap:
                    behind["y"] = ahead["y"] - min_gap


def spawn_traffic(dt):
    global spawn_countdown
    spawn_countdown -= dt
    if spawn_countdown > 0:
        return
    car = safe_spawn_car()
    if car is not None and len(cars) < 12:
        cars.append(car)
    score_factor = min(score / 150, 1)
    spawn_countdown = random.uniform(0.45 - 0.15 * score_factor, 1.50 - 0.30 * score_factor)


def anti_camping():
    global last_player_lane, last_player_x, lane_stay_start, anti_camping_spawned
    now = time.monotonic()
    lane = player_lane()
    # Track actual horizontal position as well as lane. A bike parked exactly on
    # a white lane marker is still camping, even if lane rounding is ambiguous.
    moved_from_spot = abs(player_x - last_player_x) >= 8
    if lane != last_player_lane or moved_from_spot:
        last_player_lane = lane
        last_player_x = player_x
        lane_stay_start = now
        anti_camping_spawned = False
        return
    max_stay = 3.0 if score < 50 else 2.7 if score < 120 else 2.4 if score < 250 else 2.0
    if now - lane_stay_start < max_stay or anti_camping_spawned:
        return
    # Force traffic onto the player's exact horizontal track, including when the
    # bike is sitting on a white lane divider. Check the sprite corridor to avoid
    # creating the forced car inside another car.
    target_x = player_x
    target_y = -500
    if len(cars) < 12 and spawn_position_is_clear(target_x, target_y):
        cars.append(create_car(lane=lane, x=target_x, y=target_y,
                               speed=random.uniform(1.0, 1.35)))
        anti_camping_spawned = True
    lane_stay_start = now

# ---------------------------------------------------------------------------
# Pixel-style drawing helpers
# ---------------------------------------------------------------------------
def text(surface, value, x, y, color=WHITE, font=FONT, center=False):
    # Antialiased text with a dark outline remains readable when the browser
    # scales the game's logical canvas to fit its viewport.
    image = font.render(str(value), True, color)
    rect = image.get_rect()
    if center:
        rect.center = (int(x), int(y))
    else:
        rect.topleft = (int(x), int(y))
    outline = font.render(str(value), True, (12, 11, 10))
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        surface.blit(outline, rect.move(dx, dy))
    surface.blit(outline, rect.move(2, 3))
    surface.blit(image, rect)
    return rect


def pixel_panel(surface, rect, fill=PANEL, border=YELLOW, width=3):
    pygame.draw.rect(surface, fill, rect)
    pygame.draw.rect(surface, border, rect, width)
    # Small square corner details instead of rounded modern UI.
    x, y, w, h = rect
    for px, py in ((x, y), (x + w - 5, y), (x, y + h - 5), (x + w - 5, y + h - 5)):
        pygame.draw.rect(surface, WHITE, (px, py, 5, 5))


def draw_button(label, rect, mouse, active=False, small=False):
    hovered = pygame.Rect(rect).collidepoint(mouse)
    fill = PANEL_HOVER if hovered or active else PANEL
    pixel_panel(canvas, rect, fill, YELLOW if hovered or active else (174, 144, 53), 2)
    text(canvas, label, rect[0] + rect[2] // 2, rect[1] + rect[3] // 2,
         YELLOW if hovered or active else WHITE, SMALL if small else FONT, center=True)
    return hovered


def draw_bike(x, y, skin=0, scale=1.0):
    colors = SKINS[max(0, min(2, skin))]
    x, y = int(x), int(y)
    # Wheels, forks, body, tank and headlamp are drawn as crisp blocky shapes.
    pygame.draw.rect(canvas, INK, (x - 10 * scale, y - 30 * scale, 20 * scale, 14 * scale))
    pygame.draw.rect(canvas, INK, (x - 10 * scale, y + 19 * scale, 20 * scale, 14 * scale))
    pygame.draw.rect(canvas, (105, 105, 105), (x - 5 * scale, y - 29 * scale, 10 * scale, 12 * scale))
    pygame.draw.rect(canvas, (105, 105, 105), (x - 5 * scale, y + 20 * scale, 10 * scale, 12 * scale))
    pygame.draw.polygon(canvas, colors["dark"], [(x, y - 24 * scale), (x - 13 * scale, y - 5 * scale), (x - 9 * scale, y + 22 * scale), (x + 9 * scale, y + 22 * scale), (x + 13 * scale, y - 5 * scale)])
    pygame.draw.rect(canvas, colors["body"], (x - 9 * scale, y - 12 * scale, 18 * scale, 28 * scale))
    pygame.draw.rect(canvas, colors["tank"], (x - 12 * scale, y - 13 * scale, 24 * scale, 14 * scale))
    pygame.draw.rect(canvas, colors["accent"], (x - 4 * scale, y - 10 * scale, 8 * scale, 5 * scale))
    pygame.draw.rect(canvas, (35, 35, 35), (x - 15 * scale, y - 26 * scale, 30 * scale, 4 * scale))
    pygame.draw.rect(canvas, YELLOW, (x - 4 * scale, y - 29 * scale, 8 * scale, 4 * scale))


def draw_car(car):
    x, y = int(car["x"]), int(car["y"])
    color = car["color"]
    # Compact, pixel-like top-down traffic sprite.
    pygame.draw.rect(canvas, INK, (x - 22, y - 29, 44, 60))
    pygame.draw.rect(canvas, color, (x - 19, y - 28, 38, 56))
    pygame.draw.rect(canvas, (35, 42, 48), (x - 14, y - 17, 28, 15))
    pygame.draw.rect(canvas, (35, 42, 48), (x - 14, y + 5, 28, 12))
    pygame.draw.rect(canvas, (185, 210, 215), (x - 12, y - 15, 24, 4))
    pygame.draw.rect(canvas, YELLOW, (x - 15, y - 26, 8, 4))
    pygame.draw.rect(canvas, YELLOW, (x + 7, y - 26, 8, 4))
    pygame.draw.rect(canvas, RED, (x - 15, y + 23, 8, 4))
    pygame.draw.rect(canvas, RED, (x + 7, y + 23, 8, 4))
    pygame.draw.rect(canvas, INK, (x - 23, y - 18, 4, 10))
    pygame.draw.rect(canvas, INK, (x + 19, y - 18, 4, 10))
    pygame.draw.rect(canvas, INK, (x - 23, y + 12, 4, 10))
    pygame.draw.rect(canvas, INK, (x + 19, y + 12, 4, 10))


def draw_road(dt, scroll):
    canvas.fill(GRASS)
    for y in range(0, LOGICAL_HEIGHT, 16):
        for x in range(0, LOGICAL_WIDTH, 16):
            if x < ROAD_LEFT or x > ROAD_RIGHT:
                n = (x * 17 + y * 31 + x * y) % 100
                if n < 10:
                    pygame.draw.rect(canvas, GRASS_DARK, (x, y, 4, 7))
                elif n < 15:
                    pygame.draw.rect(canvas, GRASS_LIGHT, (x + 5, y + 3, 5, 3))
    pygame.draw.rect(canvas, ROAD, (ROAD_LEFT, 0, ROAD_WIDTH, LOGICAL_HEIGHT))
    for y in range(15, LOGICAL_HEIGHT, 27):
        x1 = ((y * 47) % (ROAD_WIDTH - 30)) + ROAD_LEFT + 15
        x2 = ((y * 83) % (ROAD_WIDTH - 30)) + ROAD_LEFT + 15
        pygame.draw.rect(canvas, ROAD_SPECK, (x1, y, 5, 3))
        pygame.draw.rect(canvas, ROAD_DARK, (x2, y + 8, 3, 3))
    pygame.draw.rect(canvas, WHITE, (ROAD_LEFT, 0, 8, LOGICAL_HEIGHT))
    pygame.draw.rect(canvas, WHITE, (ROAD_RIGHT - 8, 0, 8, LOGICAL_HEIGHT))
    offset = int(scroll) % 55
    for lane in range(1, LANE_COUNT):
        x = ROAD_LEFT + lane * LANE_WIDTH
        y = -55 + offset
        while y < LOGICAL_HEIGHT:
            pygame.draw.rect(canvas, WHITE, (x - 3, y, 6, 27))
            y += 55


def button_rects():
    return {
        "START": pygame.Rect(300, 190, 300, 54),
        "SKINS": pygame.Rect(300, 260, 300, 54),
        "SETTINGS": pygame.Rect(300, 330, 300, 54),
        "EXIT": pygame.Rect(300, 400, 300, 54),
    }


def draw_menu(mouse):
    canvas.fill(BROWN)
    # Pixel confetti texture kept subtle so text remains the focus.
    for x in range(28, LOGICAL_WIDTH, 38):
        y = (x * 23) % LOGICAL_HEIGHT
        pygame.draw.rect(canvas, BROWN_LIGHT, (x, y, 3, 3))
    text(canvas, "BIKE RIDE", 450, 83, YELLOW, TITLE, center=True)
    text(canvas, "PIXEL HIGHWAY", 450, 137, WHITE, MEDIUM, center=True)
    pygame.draw.rect(canvas, YELLOW, (310, 158, 280, 3))
    for label, rect in button_rects().items():
        draw_button(label, rect, mouse)
    text(canvas, f"LAST SCORE  {progress['last_score']}", 450, 511, WHITE, FONT, center=True)
    text(canvas, f"HIGH SCORE  {progress['high_score']}", 450, 542, WHITE, FONT, center=True)
    text(canvas, f"TOTAL DODGED  {progress['total_dodged']}", 450, 573, MUTED, SMALL, center=True)
    text(canvas, "CLICK A BUTTON", 450, 644, MUTED, SMALL, center=True)


def draw_skins(mouse):
    canvas.fill(BROWN)
    text(canvas, "BIKE SKINS", 450, 78, YELLOW, HUGE, center=True)
    card_rects = [pygame.Rect(80, 160, 220, 300), pygame.Rect(340, 160, 220, 300), pygame.Rect(600, 160, 220, 300)]
    for i, rect in enumerate(card_rects):
        unlocked = i == 0 or (i == 1 and progress["total_dodged"] >= 120) or (i == 2 and progress["total_dodged"] >= 400)
        selected = progress["selected_skin"] == i
        pixel_panel(canvas, rect, BROWN_LIGHT if selected else PANEL, YELLOW if selected else (125, 111, 77), 3)
        draw_bike(rect.centerx, 280, i, 1.25)
        text(canvas, SKINS[i]["name"], rect.centerx, 365, WHITE, FONT, center=True)
        if unlocked:
            text(canvas, "UNLOCKED", rect.centerx, 405, YELLOW if selected else WHITE, SMALL, center=True)
            text(canvas, "SELECTED" if selected else "CLICK TO SELECT", rect.centerx, 430, MUTED, SMALL, center=True)
        else:
            threshold = 120 if i == 1 else 400
            text(canvas, "LOCKED", rect.centerx, 405, RED, SMALL, center=True)
            text(canvas, f"{threshold} DODGES", rect.centerx, 430, MUTED, SMALL, center=True)
    draw_button("BACK", (350, 520, 200, 52), mouse)
    text(canvas, f"TOTAL DODGED: {progress['total_dodged']}", 450, 602, MUTED, SMALL, center=True)
    return card_rects


def draw_settings(mouse):
    canvas.fill(BROWN)
    text(canvas, "SETTINGS", 450, 100, YELLOW, HUGE, center=True)
    text(canvas, "STEERING SENSITIVITY", 450, 215, WHITE, FONT, center=True)
    text(canvas, str(progress["sensitivity"]), 450, 263, YELLOW, MEDIUM, center=True)
    track = pygame.Rect(200, 310, 500, 14)
    pygame.draw.rect(canvas, PANEL, track)
    pygame.draw.rect(canvas, (130, 111, 67), track, 2)
    fraction = (progress["sensitivity"] - 5) / 55
    pygame.draw.rect(canvas, YELLOW, (track.x, track.y, int(track.w * fraction), track.h))
    knob_x = track.x + int(track.w * fraction)
    pygame.draw.rect(canvas, WHITE, (knob_x - 7, track.y - 7, 14, 28))
    text(canvas, "5", 195, 343, MUTED, SMALL)
    text(canvas, "60", 685, 343, MUTED, SMALL)
    text(canvas, "A/D moves the bike by this amount per key press.", 450, 382, MUTED, SMALL, center=True)
    draw_button("RESET ALL DATA", (300, 430, 300, 48), mouse)
    draw_button("BACK", (350, 510, 200, 52), mouse)
    return track


def draw_hud():
    pixel_panel(canvas, (15, 15, 245, 88), INK, YELLOW, 2)
    text(canvas, f"DODGED: {score}", 29, 28, WHITE, FONT)
    text(canvas, f"BEST: {progress['high_score']}", 29, 56, MUTED, SMALL)
    pixel_panel(canvas, (690, 15, 190, 48), INK, YELLOW, 2)
    text(canvas, f"SPEED: {bike_speed}", 785, 39, WHITE, FONT, center=True)
    text(canvas, "A/D STEER   W/S SPEED", 450, 674, WHITE, SMALL, center=True)
    draw_button("MENU", (730, 75, 130, 40), mouse_pos, small=True)


def touch_control_rects():
    """Large tap targets in the grassy shoulders, clear of traffic lanes."""
    return {
        "left": pygame.Rect(8, 437, 84, 86),
        "right": pygame.Rect(8, 535, 84, 86),
        "accelerate": pygame.Rect(808, 437, 84, 86),
        "brake": pygame.Rect(808, 535, 84, 86),
    }


def touch_control_at(pos):
    for name, rect in touch_control_rects().items():
        if rect.collidepoint(pos):
            return name
    return None


def apply_touch_control(name):
    """Apply one button press, matching the keyboard's one-step actions."""
    global player_x, bike_speed
    if name == "left":
        player_x = max(ROAD_LEFT + 35, player_x - progress["sensitivity"])
    elif name == "right":
        player_x = min(ROAD_RIGHT - 35, player_x + progress["sensitivity"])
    elif name == "accelerate":
        bike_speed = min(20, bike_speed + 1)
    elif name == "brake":
        bike_speed = max(1, bike_speed - 1)


def draw_touch_controls(mouse):
    labels = {"left": "A <", "right": "D >", "accelerate": "W +", "brake": "S -"}
    pressed = set(touch_controls.values())
    if mouse_down and mouse_control:
        pressed.add(mouse_control)
    for name, rect in touch_control_rects().items():
        draw_button(labels[name], rect, mouse, active=name in pressed, small=True)


def draw_game_over(mouse):
    overlay = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT), pygame.SRCALPHA)
    overlay.fill((10, 8, 8, 175))
    canvas.blit(overlay, (0, 0))
    panel = pygame.Rect(200, 205, 500, 290)
    pixel_panel(canvas, panel, BROWN, YELLOW, 4)
    text(canvas, "GAME OVER", 450, 255, RED, HUGE, center=True)
    text(canvas, f"CARS DODGED: {score}", 450, 315, WHITE, FONT, center=True)
    text(canvas, f"BEST: {progress['high_score']}", 450, 348, MUTED, SMALL, center=True)
    draw_button("RESTART", (255, 405, 175, 52), mouse)
    draw_button("MENU", (470, 405, 175, 52), mouse)


def logical_mouse(pos):
    ww, wh = window.get_size()
    scale = min(ww / LOGICAL_WIDTH, wh / LOGICAL_HEIGHT)
    draw_w, draw_h = int(LOGICAL_WIDTH * scale), int(LOGICAL_HEIGHT * scale)
    ox, oy = (ww - draw_w) // 2, (wh - draw_h) // 2
    return ((pos[0] - ox) / scale, (pos[1] - oy) / scale)


def begin_game():
    global state
    reset_game()
    state = "game"


def reset_progress():
    progress.update(default_data())
    save_data()


def request_exit():
    """Try to close the browser tab; browsers may block script-initiated closes."""
    global running, state
    # Exit is intentionally destructive: clear and persist all saved progress
    # before asking the browser to close this tab.
    reset_progress()
    browser_window = None
    try:
        browser_window = getattr(browser_platform, "window", None) if browser_platform else None
    except Exception:
        browser_window = None
    js_window = None
    try:
        from js import window as js_window
    except Exception:
        pass
    is_browser = sys.platform in ("emscripten", "wasi") or browser_window is not None or js_window is not None
    if is_browser:
        try:
            if js_window is not None:
                js_window.close()
            elif browser_window is not None:
                browser_window.close()
        except Exception:
            pass
        # Stay alive only if the browser blocks the close request, so the user
        # sees a clear fallback rather than an empty canvas.
        state = "exit"
    else:
        running = False


def draw_exit_screen():
    canvas.fill(BROWN)
    pixel_panel(canvas, (105, 195, 690, 300), BROWN, YELLOW, 4)
    text(canvas, "EXIT REQUESTED", 450, 260, YELLOW, HUGE, center=True)
    text(canvas, "Your browser blocked automatic tab closing.", 450, 330, WHITE, FONT, center=True)
    text(canvas, "Please close this browser tab to exit.", 450, 370, WHITE, FONT, center=True)
    draw_button("BACK TO MENU", (325, 435, 250, 52), mouse_pos)

# ---------------------------------------------------------------------------
# Main loop: Pygbag-compatible async entry point; no asyncio.run().
# ---------------------------------------------------------------------------
async def main():
    global running, state, mouse_pos, mouse_down, settings_dragging
    global player_x, bike_speed, score, cars, anti_camping_spawned
    global lane_stay_start, last_player_lane, menu_message, window
    global mouse_control, speed_repeat_at
    global touch_controls
    scroll = 0.0
    confirm_reset = False

    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        mouse_pos = logical_mouse(pygame.mouse.get_pos())
        mouse = (int(mouse_pos[0]), int(mouse_pos[1]))
        clicked = False

        for event in pygame.event.get():
            # SDL can synthesize mouse events from a touch; FINGER events below
            # handle those directly and allow simultaneous on-screen buttons.
            if getattr(event, "touch", False) and event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                continue
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE:
                window = pygame.display.set_mode(event.size, pygame.RESIZABLE)
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mouse_down = True
                clicked = True
                mouse_pos = logical_mouse(event.pos)
                mouse = (int(mouse_pos[0]), int(mouse_pos[1]))
                if state == "game":
                    mouse_control = touch_control_at(mouse)
                    if mouse_control:
                        apply_touch_control(mouse_control)
                        speed_repeat_at = time.monotonic() + 0.35
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                mouse_down = False
                settings_dragging = False
                mouse_control = None
                speed_repeat_at = 0.0
            elif hasattr(pygame, "FINGERDOWN") and event.type == pygame.FINGERDOWN:
                ww, wh = window.get_size()
                mouse_pos = logical_mouse((event.x * ww, event.y * wh))
                mouse = (int(mouse_pos[0]), int(mouse_pos[1]))
                clicked = True
                if state == "game":
                    name = touch_control_at(mouse)
                    if name:
                        touch_controls[event.finger_id] = name
                        apply_touch_control(name)
                        speed_repeat_at = time.monotonic() + 0.35
            elif hasattr(pygame, "FINGERMOTION") and event.type == pygame.FINGERMOTION:
                ww, wh = window.get_size()
                mouse_pos = logical_mouse((event.x * ww, event.y * wh))
                mouse = (int(mouse_pos[0]), int(mouse_pos[1]))
            elif hasattr(pygame, "FINGERUP") and event.type == pygame.FINGERUP:
                touch_controls.pop(event.finger_id, None)
                ww, wh = window.get_size()
                mouse_pos = logical_mouse((event.x * ww, event.y * wh))
                mouse = (int(mouse_pos[0]), int(mouse_pos[1]))
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if state in ("game", "gameover"):
                        state = "menu"
                        save_data()
                    else:
                        request_exit()
                elif state == "game":
                    if event.key in (pygame.K_a, pygame.K_LEFT):
                        player_x = max(ROAD_LEFT + 35, player_x - progress["sensitivity"])
                    elif event.key in (pygame.K_d, pygame.K_RIGHT):
                        player_x = min(ROAD_RIGHT - 35, player_x + progress["sensitivity"])
                    elif event.key in (pygame.K_w, pygame.K_UP):
                        bike_speed = min(20, bike_speed + 1)
                    elif event.key in (pygame.K_s, pygame.K_DOWN):
                        bike_speed = max(1, bike_speed - 1)
                    elif event.key == pygame.K_b:
                        progress["last_score"] = score
                        save_data()
                        state = "menu"
                elif state == "gameover":
                    if event.key == pygame.K_r:
                        begin_game()
                    elif event.key == pygame.K_b:
                        state = "menu"

        if state == "menu":
            draw_menu(mouse)
            if clicked:
                for label, rect in button_rects().items():
                    if rect.collidepoint(mouse):
                        if label == "START": begin_game()
                        elif label == "SKINS": state = "skins"
                        elif label == "SETTINGS": state = "settings"
                        elif label == "EXIT": request_exit()
        elif state == "skins":
            cards = draw_skins(mouse)
            if clicked:
                if pygame.Rect(350, 520, 200, 52).collidepoint(mouse):
                    state = "menu"
                else:
                    for i, rect in enumerate(cards):
                        unlocked = i == 0 or (i == 1 and progress["total_dodged"] >= 120) or (i == 2 and progress["total_dodged"] >= 400)
                        if rect.collidepoint(mouse) and unlocked:
                            progress["selected_skin"] = i
                            save_data()
        elif state == "settings":
            track = draw_settings(mouse)
            if clicked and track.inflate(28, 36).collidepoint(mouse):
                settings_dragging = True
            if settings_dragging and mouse_down:
                fraction = max(0.0, min(1.0, (mouse[0] - track.x) / track.w))
                progress["sensitivity"] = max(5, min(60, round(5 + fraction * 55)))
                save_data()
            if clicked and pygame.Rect(300, 430, 300, 48).collidepoint(mouse):
                confirm_reset = True
            if clicked and pygame.Rect(350, 510, 200, 52).collidepoint(mouse):
                state = "menu"
            if confirm_reset:
                shade = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT), pygame.SRCALPHA)
                shade.fill((0, 0, 0, 185))
                canvas.blit(shade, (0, 0))
                pixel_panel(canvas, (180, 220, 540, 245), BROWN, RED, 4)
                text(canvas, "RESET ALL DATA?", 450, 260, RED, MEDIUM, center=True)
                text(canvas, "This cannot be undone.", 450, 305, WHITE, SMALL, center=True)
                draw_button("YES, RESET", (245, 365, 180, 48), mouse)
                draw_button("CANCEL", (475, 365, 180, 48), mouse)
                if clicked and pygame.Rect(245, 365, 180, 48).collidepoint(mouse):
                    reset_progress()
                    confirm_reset = False
                elif clicked and pygame.Rect(475, 365, 180, 48).collidepoint(mouse):
                    confirm_reset = False
        elif state in ("game", "gameover"):
            draw_road(dt, scroll)
            if state == "game":
                scroll += (70 + bike_speed * 5) * dt
                spawn_traffic(dt)
                anti_camping()
                move_amount = bike_speed * 22 * dt
                keys = pygame.key.get_pressed()
                held_controls = set(touch_controls.values())
                if mouse_down and mouse_control:
                    held_controls.add(mouse_control)
                if keys[pygame.K_a] or keys[pygame.K_LEFT] or "left" in held_controls:
                    player_x -= move_amount
                if keys[pygame.K_d] or keys[pygame.K_RIGHT] or "right" in held_controls:
                    player_x += move_amount
                now = time.monotonic()
                speed_control = "accelerate" if "accelerate" in held_controls else "brake" if "brake" in held_controls else None
                if speed_control and now >= speed_repeat_at:
                    apply_touch_control(speed_control)
                    speed_repeat_at = now + 0.22
                player_x = max(ROAD_LEFT + 35, min(ROAD_RIGHT - 35, player_x))
                for car in cars:
                    car["y"] += bike_speed * car["speed"] * 60 * dt
                separate_overlapping_cars()
                player_rect = pygame.Rect(int(player_x - 16), PLAYER_Y - 29, 32, 58)
                crashed = False
                remaining = []
                for car in cars:
                    car_rect = pygame.Rect(int(car["x"] - 20), int(car["y"] - 27), 40, 54)
                    if player_rect.colliderect(car_rect):
                        crashed = True
                    if car["y"] <= LOGICAL_HEIGHT + 70:
                        remaining.append(car)
                    elif not car.get("counted"):
                        score += 1
                        progress["total_dodged"] += 1
                        car["counted"] = True
                cars = remaining
                progress["high_score"] = max(progress["high_score"], score)
                if crashed:
                    state = "gameover"
                    progress["last_score"] = score
                    save_data()
                for car in cars:
                    draw_car(car)
                draw_bike(player_x, PLAYER_Y, progress["selected_skin"])
                draw_hud()
                draw_touch_controls(mouse)
                if clicked and pygame.Rect(730, 75, 130, 40).collidepoint(mouse):
                    progress["last_score"] = score
                    save_data()
                    state = "menu"
            else:
                for car in cars:
                    draw_car(car)
                draw_bike(player_x, PLAYER_Y, progress["selected_skin"])
                draw_hud()
                draw_game_over(mouse)
                if clicked:
                    if pygame.Rect(255, 405, 175, 52).collidepoint(mouse):
                        begin_game()
                    elif pygame.Rect(470, 405, 175, 52).collidepoint(mouse):
                        state = "menu"
                # Ensure a last score is recorded even if the browser is closed soon.
                progress["last_score"] = score
                save_data()

        elif state == "exit":
            draw_exit_screen()
            if clicked and pygame.Rect(325, 435, 250, 52).collidepoint(mouse):
                state = "menu"
        # Crisp, aspect-preserving nearest-neighbour scaling for resizable windows.
        window.fill(INK)
        ww, wh = window.get_size()
        scale = min(ww / LOGICAL_WIDTH, wh / LOGICAL_HEIGHT)
        scaled_size = (max(1, int(LOGICAL_WIDTH * scale)), max(1, int(LOGICAL_HEIGHT * scale)))
        scaled = pygame.transform.scale(canvas, scaled_size)
        window.blit(scaled, ((ww - scaled_size[0]) // 2, (wh - scaled_size[1]) // 2))
        pygame.display.flip()
        await asyncio.sleep(0)

    save_data()
    pygame.quit()


if __name__ == "__main__":
    # Pygbag invokes the async main entry point; this fallback is for ordinary
    # desktop Python. Pygbag's generated runner discovers and awaits main().
    try:
        asyncio.run(main())
    except RuntimeError:
        pass
