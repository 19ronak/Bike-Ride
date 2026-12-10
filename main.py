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
layout_key = None
portrait_mode = False
settings_touch_id = None
last_saved_json = None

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
    {"name": "BLUE", "body": (35, 105, 225), "dark": (18, 48, 120), "tank": (70, 155, 255), "accent": (205, 235, 255)},
    {"name": "PINK", "body": (220, 65, 150), "dark": (120, 28, 80), "tank": (250, 105, 185), "accent": (255, 210, 235)},
    {"name": "ORANGE", "body": (225, 95, 25), "dark": (125, 45, 12), "tank": (255, 145, 45), "accent": (255, 225, 175)},
]
CAR_COLORS = [(30, 30, 220), (220, 60, 30), (30, 150, 220), (180, 60, 180), (40, 180, 180), (120, 120, 220), (190, 150, 40)]

pygame.init()
pygame.display.set_caption("BIKE RIDE — PIXEL HIGHWAY")
window = pygame.display.set_mode((LOGICAL_WIDTH, LOGICAL_HEIGHT), pygame.RESIZABLE)
canvas = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT))
scaled_canvas = None
scaled_canvas_size = None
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
    global last_saved_json
    data = normalize_data(progress)
    progress.update(data)
    serialized = json.dumps(data, sort_keys=True)
    if serialized == last_saved_json:
        return
    storage = browser_storage()
    if storage is not None:
        try:
            storage.setItem(SAVE_KEY, serialized)
            last_saved_json = serialized
            return
        except Exception:
            pass
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as handle:
            for key in ("high_score", "total_dodged", "last_score", "sensitivity", "selected_skin"):
                handle.write(f"{data[key]}\n")
        last_saved_json = serialized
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


def configure_layout():
    """Choose a logical canvas matching the current viewport orientation."""
    global LOGICAL_WIDTH, LOGICAL_HEIGHT, ROAD_LEFT, ROAD_RIGHT, ROAD_WIDTH
    global LANE_WIDTH, PLAYER_Y, canvas, player_x, last_player_x
    global last_player_lane, lane_stay_start, anti_camping_spawned
    global layout_key, portrait_mode

    ww, wh = window.get_size()
    ww, wh = max(1, ww), max(1, wh)
    portrait = wh > ww * 1.08
    if portrait:
        height = 1000
        width = max(360, round(height * ww / wh))
    else:
        width = 900
        height = max(430, min(900, round(width * wh / ww)))
    key = (width, height, portrait)
    if key == layout_key:
        return

    lane = player_lane() if layout_key is not None else 3
    LOGICAL_WIDTH, LOGICAL_HEIGHT = width, height
    portrait_mode = portrait
    ROAD_LEFT = max(44, round(width * (0.13 if portrait else 0.112)))
    ROAD_RIGHT = width - ROAD_LEFT
    ROAD_WIDTH = ROAD_RIGHT - ROAD_LEFT
    LANE_WIDTH = max(1, ROAD_WIDTH // LANE_COUNT)
    PLAYER_Y = round(height * (0.76 if portrait else 0.815))
    canvas = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT))
    player_x = lane_x(lane)
    last_player_x = player_x
    last_player_lane = lane
    lane_stay_start = time.monotonic()
    anti_camping_spawned = False
    for car in cars:
        car["x"] = lane_x(max(0, min(LANE_COUNT - 1, int(car.get("lane", 0)))))
    layout_key = key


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
    width = round(LOGICAL_WIDTH * (0.82 if portrait_mode else 0.34))
    height = 68 if portrait_mode else max(42, min(54, round(LOGICAL_HEIGHT * 0.077)))
    gap = 20 if portrait_mode else max(10, round(height * 0.27))
    top = round(LOGICAL_HEIGHT * (0.275 if portrait_mode else 0.27))
    left = (LOGICAL_WIDTH - width) // 2
    return {label: pygame.Rect(left, top + i * (height + gap), width, height)
            for i, label in enumerate(("START", "SKINS", "SETTINGS", "EXIT"))}


def draw_menu(mouse):
    canvas.fill(BROWN)
    for x in range(22, LOGICAL_WIDTH, max(25, LOGICAL_WIDTH // 24)):
        y = (x * 23) % LOGICAL_HEIGHT
        pygame.draw.rect(canvas, BROWN_LIGHT, (x, y, 3, 3))
    center_x = LOGICAL_WIDTH // 2
    text(canvas, "BIKE RIDE", center_x, round(LOGICAL_HEIGHT * 0.105), YELLOW, TITLE, center=True)
    text(canvas, "PIXEL HIGHWAY", center_x, round(LOGICAL_HEIGHT * 0.19), WHITE, MEDIUM, center=True)
    line_width = min(round(LOGICAL_WIDTH * 0.48), 420)
    pygame.draw.rect(canvas, YELLOW, (center_x - line_width // 2, round(LOGICAL_HEIGHT * 0.225), line_width, 3))
    for label, rect in button_rects().items():
        draw_button(label, rect, mouse)
    stats_y = round(LOGICAL_HEIGHT * (0.765 if portrait_mode else 0.77))
    stats_gap = 32 if portrait_mode else 26
    text(canvas, f"LAST SCORE  {progress['last_score']}", center_x, stats_y, WHITE, FONT, center=True)
    text(canvas, f"HIGH SCORE  {progress['high_score']}", center_x, stats_y + stats_gap, WHITE, FONT, center=True)
    text(canvas, f"TOTAL DODGED  {progress['total_dodged']}", center_x, stats_y + stats_gap * 2, MUTED, SMALL, center=True)
    text(canvas, "TAP A BUTTON" if portrait_mode else "CLICK A BUTTON", center_x,
         LOGICAL_HEIGHT - 22, MUTED, SMALL, center=True)


def draw_skins(mouse):
    canvas.fill(BROWN)
    center_x = LOGICAL_WIDTH // 2
    text(canvas, "BIKE SKINS", center_x, round(LOGICAL_HEIGHT * 0.09), YELLOW, HUGE, center=True)
    if portrait_mode:
        card_width = LOGICAL_WIDTH - 36
        card_height = 142
        card_rects = [pygame.Rect(18, round(LOGICAL_HEIGHT * 0.17) + i * 154, card_width, card_height)
                      for i in range(3)]
    else:
        card_width = min(250, (LOGICAL_WIDTH - 100) // 3)
        card_height = round(LOGICAL_HEIGHT * 0.46)
        gap = (LOGICAL_WIDTH - 3 * card_width) // 4
        card_rects = [pygame.Rect(gap + i * (card_width + gap), round(LOGICAL_HEIGHT * 0.22),
                                  card_width, card_height) for i in range(3)]
    for i, rect in enumerate(card_rects):
        unlocked = i == 0 or (i == 1 and progress["total_dodged"] >= 120) or (i == 2 and progress["total_dodged"] >= 400)
        selected = progress["selected_skin"] == i
        pixel_panel(canvas, rect, BROWN_LIGHT if selected else PANEL, YELLOW if selected else (125, 111, 77), 3)
        if portrait_mode:
            draw_bike(rect.x + 78, rect.centery, i, 1.0)
            label_x = rect.x + 155
            text(canvas, SKINS[i]["name"], label_x, rect.y + 35, WHITE, FONT)
            first_y, second_y = rect.y + 70, rect.y + 102
        else:
            draw_bike(rect.centerx, rect.y + round(rect.height * 0.34), i, 1.15)
            label_x = rect.centerx
            text(canvas, SKINS[i]["name"], label_x, rect.y + round(rect.height * 0.62), WHITE, FONT, center=True)
            first_y, second_y = rect.y + round(rect.height * 0.75), rect.y + round(rect.height * 0.84)
        if unlocked:
            text(canvas, "UNLOCKED", label_x, first_y, YELLOW if selected else WHITE, SMALL, center=not portrait_mode)
            text(canvas, "SELECTED" if selected else ("TAP TO SELECT" if portrait_mode else "CLICK TO SELECT"),
                 label_x, second_y, MUTED, SMALL, center=not portrait_mode)
        else:
            threshold = 120 if i == 1 else 400
            text(canvas, "LOCKED", label_x, first_y, RED, SMALL, center=not portrait_mode)
            text(canvas, f"{threshold} DODGES", label_x, second_y, MUTED, SMALL, center=not portrait_mode)
    back = back_button_rect()
    draw_button("BACK", back, mouse)
    text(canvas, f"TOTAL DODGED: {progress['total_dodged']}", center_x,
         LOGICAL_HEIGHT - 28, MUTED, SMALL, center=True)
    return card_rects


def back_button_rect():
    width = min(220, round(LOGICAL_WIDTH * 0.46))
    height = 56 if portrait_mode else 48
    return pygame.Rect((LOGICAL_WIDTH - width) // 2, round(LOGICAL_HEIGHT * (0.78 if portrait_mode else 0.79)), width, height)


def settings_slider_rect():
    return pygame.Rect(round(LOGICAL_WIDTH * 0.18), round(LOGICAL_HEIGHT * 0.43),
                       round(LOGICAL_WIDTH * 0.64), 16)


def settings_reset_rect():
    width = round(LOGICAL_WIDTH * 0.70)
    return pygame.Rect((LOGICAL_WIDTH - width) // 2, round(LOGICAL_HEIGHT * 0.64), width, 54 if portrait_mode else 48)


def reset_confirmation_rects():
    width = min(540, round(LOGICAL_WIDTH * 0.90))
    height = 250 if portrait_mode else 220
    x = (LOGICAL_WIDTH - width) // 2
    y = (LOGICAL_HEIGHT - height) // 2
    button_width = round((width - 48) / 2)
    button_y = y + height - 68
    return pygame.Rect(x + 16, button_y, button_width, 50), pygame.Rect(x + 32 + button_width, button_y, button_width, 50)


def draw_settings(mouse):
    canvas.fill(BROWN)
    center_x = LOGICAL_WIDTH // 2
    text(canvas, "SETTINGS", center_x, round(LOGICAL_HEIGHT * 0.12), YELLOW, HUGE, center=True)
    text(canvas, "STEERING SENSITIVITY", center_x, round(LOGICAL_HEIGHT * 0.28), WHITE, FONT, center=True)
    text(canvas, str(progress["sensitivity"]), center_x, round(LOGICAL_HEIGHT * 0.35), YELLOW, MEDIUM, center=True)
    track = settings_slider_rect()
    pygame.draw.rect(canvas, PANEL, track)
    pygame.draw.rect(canvas, (130, 111, 67), track, 2)
    fraction = (progress["sensitivity"] - 5) / 55
    pygame.draw.rect(canvas, YELLOW, (track.x, track.y, int(track.w * fraction), track.h))
    knob_x = track.x + int(track.w * fraction)
    pygame.draw.rect(canvas, WHITE, (knob_x - 9, track.y - 10, 18, 36))
    text(canvas, "5", track.x, track.y + 34, MUTED, SMALL)
    text(canvas, "60", track.right - 28, track.y + 34, MUTED, SMALL)
    text(canvas, "A/D moves the bike by this amount per key press.", center_x,
         round(LOGICAL_HEIGHT * 0.56), MUTED, SMALL, center=True)
    draw_button("RESET ALL DATA", settings_reset_rect(), mouse)
    draw_button("BACK", back_button_rect(), mouse)
    return track


def draw_hud():
    if portrait_mode:
        pixel_panel(canvas, (10, 10, LOGICAL_WIDTH - 20, 82), INK, YELLOW, 2)
        text(canvas, f"DODGED: {score}", 22, 22, WHITE, FONT)
        text(canvas, f"BEST: {progress['high_score']}", 22, 53, MUTED, SMALL)
        text(canvas, f"SPD {bike_speed}", LOGICAL_WIDTH - 80, 40, WHITE, SMALL, center=True)
        draw_button("MENU", game_menu_button_rect(), mouse_pos, small=True)
        text(canvas, "A/D STEER   W/S SPEED", LOGICAL_WIDTH // 2, PLAYER_Y + 54, MUTED, SMALL, center=True)
    else:
        pixel_panel(canvas, (15, 12, 245, 82), INK, YELLOW, 2)
        text(canvas, f"DODGED: {score}", 29, 22, WHITE, FONT)
        text(canvas, f"BEST: {progress['high_score']}", 29, 49, MUTED, SMALL)
        pixel_panel(canvas, (LOGICAL_WIDTH - 210, 12, 195, 46), INK, YELLOW, 2)
        text(canvas, f"SPEED: {bike_speed}", LOGICAL_WIDTH - 112, 35, WHITE, FONT, center=True)
        draw_button("MENU", game_menu_button_rect(), mouse_pos, small=True)
        text(canvas, "A/D STEER   W/S SPEED", LOGICAL_WIDTH // 2, LOGICAL_HEIGHT - 22, WHITE, SMALL, center=True)


def game_menu_button_rect():
    if portrait_mode:
        return pygame.Rect(LOGICAL_WIDTH - 106, 102, 94, 42)
    return pygame.Rect(LOGICAL_WIDTH - 168, 68, 130, 40)


def touch_control_rects():
    """Thumb-sized touch targets positioned outside the central bike path."""
    if portrait_mode:
        width = min(92, max(76, (LOGICAL_WIDTH - 48) // 4))
        gap = 8
        y = LOGICAL_HEIGHT - 122
        left_x = 12
        right_x = LOGICAL_WIDTH - 12 - width
        return {
            "left": pygame.Rect(left_x, y, width, 78),
            "right": pygame.Rect(left_x + width + gap, y, width, 78),
            "accelerate": pygame.Rect(right_x - width - gap, y, width, 78),
            "brake": pygame.Rect(right_x, y, width, 78),
        }
    y1 = max(120, LOGICAL_HEIGHT - 220)
    y2 = max(220, LOGICAL_HEIGHT - 122)
    return {
        "left": pygame.Rect(8, y1, 84, 82),
        "right": pygame.Rect(8, y2, 84, 82),
        "accelerate": pygame.Rect(LOGICAL_WIDTH - 92, y1, 84, 82),
        "brake": pygame.Rect(LOGICAL_WIDTH - 92, y2, 84, 82),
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
    panel_width = min(560, round(LOGICAL_WIDTH * 0.88))
    panel_height = round(LOGICAL_HEIGHT * (0.42 if portrait_mode else 0.58))
    panel = pygame.Rect((LOGICAL_WIDTH - panel_width) // 2,
                        (LOGICAL_HEIGHT - panel_height) // 2,
                        panel_width, panel_height)
    pixel_panel(canvas, panel, BROWN, YELLOW, 4)
    center_x = LOGICAL_WIDTH // 2
    text(canvas, "GAME OVER", center_x, panel.y + panel.height * 0.20, RED, HUGE, center=True)
    text(canvas, f"CARS DODGED: {score}", center_x, panel.y + panel.height * 0.40, WHITE, FONT, center=True)
    text(canvas, f"BEST: {progress['high_score']}", center_x, panel.y + panel.height * 0.53, MUTED, SMALL, center=True)
    button_y = panel.y + round(panel.height * 0.70)
    button_w = min(190, round((panel.width - 52) / 2))
    button_h = min(58, max(44, round(panel.height * 0.17)))
    left_x = center_x - button_w - 8
    right_x = center_x + 8
    draw_button("RESTART", (left_x, button_y, button_w, button_h), mouse)
    draw_button("MENU", (right_x, button_y, button_w, button_h), mouse)


def logical_mouse(pos):
    ww, wh = window.get_size()
    scale = min(ww / LOGICAL_WIDTH, wh / LOGICAL_HEIGHT)
    draw_w, draw_h = int(LOGICAL_WIDTH * scale), int(LOGICAL_HEIGHT * scale)
    ox, oy = (ww - draw_w) // 2, (wh - draw_h) // 2
    return ((pos[0] - ox) / scale, (pos[1] - oy) / scale)


def begin_game():
    global state
    release_held_inputs()
    reset_game()
    state = "game"


def reset_progress():
    progress.update(default_data())
    save_data()


def game_over_button_rects():
    panel_width = min(560, round(LOGICAL_WIDTH * 0.88))
    panel_height = round(LOGICAL_HEIGHT * (0.42 if portrait_mode else 0.58))
    panel_x = (LOGICAL_WIDTH - panel_width) // 2
    panel_y = (LOGICAL_HEIGHT - panel_height) // 2
    button_w = min(190, round((panel_width - 52) / 2))
    button_h = min(58, max(44, round(panel_height * 0.17)))
    center_x = LOGICAL_WIDTH // 2
    button_y = panel_y + round(panel_height * 0.70)
    return (pygame.Rect(center_x - button_w - 8, button_y, button_w, button_h),
            pygame.Rect(center_x + 8, button_y, button_w, button_h))


def release_held_inputs():
    """Clear any mouse, touch, or slider capture when focus/state changes."""
    global mouse_down, settings_dragging, mouse_control, speed_repeat_at, settings_touch_id
    mouse_down = False
    settings_dragging = False
    mouse_control = None
    speed_repeat_at = 0.0
    settings_touch_id = None
    touch_controls.clear()


def set_sensitivity_from_x(x):
    track = settings_slider_rect()
    fraction = max(0.0, min(1.0, (x - track.x) / max(1, track.w)))
    value = max(5, min(60, round(5 + fraction * 55)))
    if value != progress["sensitivity"]:
        progress["sensitivity"] = value
        save_data()


def request_exit():
    """Try to close the browser tab; browsers may block script-initiated closes."""
    global running, state
    release_held_inputs()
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
    center_x = LOGICAL_WIDTH // 2
    panel_width = min(720, round(LOGICAL_WIDTH * 0.90))
    panel_height = round(LOGICAL_HEIGHT * 0.44)
    panel = pygame.Rect((LOGICAL_WIDTH - panel_width) // 2,
                        (LOGICAL_HEIGHT - panel_height) // 2,
                        panel_width, panel_height)
    pixel_panel(canvas, panel, BROWN, YELLOW, 4)
    text(canvas, "EXIT REQUESTED", center_x, panel.y + panel.height * 0.24, YELLOW, HUGE, center=True)
    text(canvas, "Your browser blocked automatic tab closing.", center_x,
         panel.y + panel.height * 0.47, WHITE, SMALL, center=True)
    text(canvas, "Please close this browser tab to exit.", center_x,
         panel.y + panel.height * 0.60, WHITE, SMALL, center=True)
    draw_button("BACK TO MENU", exit_back_button_rect(), mouse_pos)


def exit_back_button_rect():
    panel_width = min(720, round(LOGICAL_WIDTH * 0.90))
    panel_height = round(LOGICAL_HEIGHT * 0.44)
    panel_y = (LOGICAL_HEIGHT - panel_height) // 2
    width = min(250, round(panel_width * 0.62))
    return pygame.Rect((LOGICAL_WIDTH - width) // 2,
                       panel_y + round(panel_height * 0.73), width, 52)

# ---------------------------------------------------------------------------
# Main loop: Pygbag-compatible async entry point; no asyncio.run().
# ---------------------------------------------------------------------------
def notify_browser_ready():
    """Hide the web loader only after the game has drawn its first frame."""
    try:
        from js import window as js_window
        loader = getattr(js_window, "BikeRideLoader", None)
        if loader is not None:
            loader.ready()
            return
    except Exception:
        pass
    try:
        loader = getattr(getattr(browser_platform, "window", None), "BikeRideLoader", None)
        if loader is not None:
            loader.ready()
    except Exception:
        pass


async def main():
    global running, state, mouse_pos, mouse_down, settings_dragging
    global player_x, bike_speed, score, cars, anti_camping_spawned
    global lane_stay_start, last_player_lane, menu_message, window
    global mouse_control, speed_repeat_at, touch_controls, settings_touch_id
    global scaled_canvas, scaled_canvas_size
    scroll = 0.0
    confirm_reset = False
    game_ready = False
    configure_layout()
    focus_lost_type = getattr(pygame, "WINDOWFOCUSLOST", -1)

    while running:
        configure_layout()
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
                if state in ("game", "gameover"):
                    progress["last_score"] = score
                save_data()
                release_held_inputs()
                running = False
            elif event.type == focus_lost_type:
                release_held_inputs()
            elif event.type == pygame.VIDEORESIZE:
                window = pygame.display.set_mode(event.size, pygame.RESIZABLE)
                configure_layout()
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
            elif event.type == pygame.MOUSEMOTION:
                mouse_pos = logical_mouse(event.pos)
                mouse = (int(mouse_pos[0]), int(mouse_pos[1]))
                if state == "game" and mouse_down:
                    mouse_control = touch_control_at(mouse)
                elif state == "settings" and settings_dragging and mouse_down and not confirm_reset:
                    set_sensitivity_from_x(mouse[0])
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                mouse_down = False
                if settings_touch_id is None:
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
                elif state == "settings" and not confirm_reset:
                    if settings_slider_rect().inflate(32, 44).collidepoint(mouse):
                        settings_touch_id = event.finger_id
                        settings_dragging = True
                        set_sensitivity_from_x(mouse[0])
            elif hasattr(pygame, "FINGERMOTION") and event.type == pygame.FINGERMOTION:
                ww, wh = window.get_size()
                mouse_pos = logical_mouse((event.x * ww, event.y * wh))
                mouse = (int(mouse_pos[0]), int(mouse_pos[1]))
                if event.finger_id == settings_touch_id and not confirm_reset:
                    set_sensitivity_from_x(mouse[0])
                elif event.finger_id in touch_controls:
                    name = touch_control_at(mouse)
                    if name:
                        touch_controls[event.finger_id] = name
                    else:
                        touch_controls.pop(event.finger_id, None)
            elif hasattr(pygame, "FINGERUP") and event.type == pygame.FINGERUP:
                touch_controls.pop(event.finger_id, None)
                if event.finger_id == settings_touch_id:
                    settings_touch_id = None
                    settings_dragging = False
                ww, wh = window.get_size()
                mouse_pos = logical_mouse((event.x * ww, event.y * wh))
                mouse = (int(mouse_pos[0]), int(mouse_pos[1]))
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if state in ("game", "gameover"):
                        progress["last_score"] = score
                        state = "menu"
                        save_data()
                        release_held_inputs()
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
                        release_held_inputs()
                elif state == "gameover":
                    if event.key == pygame.K_r:
                        begin_game()
                    elif event.key == pygame.K_b:
                        progress["last_score"] = score
                        save_data()
                        state = "menu"
                        release_held_inputs()

        configure_layout()
        mouse_pos = logical_mouse(pygame.mouse.get_pos()) if not clicked else mouse_pos
        mouse = (int(mouse_pos[0]), int(mouse_pos[1]))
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
                if back_button_rect().collidepoint(mouse):
                    state = "menu"
                else:
                    for i, rect in enumerate(cards):
                        unlocked = i == 0 or (i == 1 and progress["total_dodged"] >= 120) or (i == 2 and progress["total_dodged"] >= 400)
                        if rect.collidepoint(mouse) and unlocked:
                            progress["selected_skin"] = i
                            save_data()
        elif state == "settings":
            draw_settings(mouse)
            if confirm_reset:
                shade = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT), pygame.SRCALPHA)
                shade.fill((0, 0, 0, 185))
                canvas.blit(shade, (0, 0))
                modal_width = min(540, round(LOGICAL_WIDTH * 0.90))
                modal_height = 250 if portrait_mode else 220
                modal = pygame.Rect((LOGICAL_WIDTH - modal_width) // 2,
                                    (LOGICAL_HEIGHT - modal_height) // 2,
                                    modal_width, modal_height)
                pixel_panel(canvas, modal, BROWN, RED, 4)
                text(canvas, "RESET ALL DATA?", LOGICAL_WIDTH // 2, modal.y + 48, RED, MEDIUM, center=True)
                text(canvas, "This cannot be undone.", LOGICAL_WIDTH // 2, modal.y + 92, WHITE, SMALL, center=True)
                yes_rect, cancel_rect = reset_confirmation_rects()
                draw_button("YES, RESET", yes_rect, mouse)
                draw_button("CANCEL", cancel_rect, mouse)
                if clicked and yes_rect.collidepoint(mouse):
                    reset_progress()
                    confirm_reset = False
                elif clicked and cancel_rect.collidepoint(mouse):
                    confirm_reset = False
            else:
                if clicked and settings_slider_rect().inflate(32, 44).collidepoint(mouse):
                    settings_dragging = True
                    set_sensitivity_from_x(mouse[0])
                if settings_dragging and mouse_down:
                    set_sensitivity_from_x(mouse[0])
                if clicked and settings_reset_rect().collidepoint(mouse):
                    confirm_reset = True
                elif clicked and back_button_rect().collidepoint(mouse):
                    confirm_reset = False
                    state = "menu"
                    release_held_inputs()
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
                speed_control = None
                if "accelerate" in held_controls and "brake" not in held_controls:
                    speed_control = "accelerate"
                elif "brake" in held_controls and "accelerate" not in held_controls:
                    speed_control = "brake"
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
                score_before_update = score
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
                if score != score_before_update:
                    save_data()
                if crashed:
                    state = "gameover"
                    progress["last_score"] = score
                    save_data()
                    release_held_inputs()
                for car in cars:
                    draw_car(car)
                draw_bike(player_x, PLAYER_Y, progress["selected_skin"])
                draw_hud()
                draw_touch_controls(mouse)
                if clicked and game_menu_button_rect().collidepoint(mouse):
                    progress["last_score"] = score
                    save_data()
                    state = "menu"
                    release_held_inputs()
            else:
                for car in cars:
                    draw_car(car)
                draw_bike(player_x, PLAYER_Y, progress["selected_skin"])
                draw_hud()
                draw_game_over(mouse)
                if clicked:
                    restart_rect, menu_rect = game_over_button_rects()
                    if restart_rect.collidepoint(mouse):
                        begin_game()
                    elif menu_rect.collidepoint(mouse):
                        progress["last_score"] = score
                        save_data()
                        state = "menu"
                        release_held_inputs()

        elif state == "exit":
            draw_exit_screen()
            if clicked and exit_back_button_rect().collidepoint(mouse):
                state = "menu"
        # Crisp, aspect-preserving nearest-neighbour scaling for resizable windows.
        window.fill(INK)
        ww, wh = window.get_size()
        scale = min(ww / LOGICAL_WIDTH, wh / LOGICAL_HEIGHT)
        scaled_size = (max(1, int(LOGICAL_WIDTH * scale)), max(1, int(LOGICAL_HEIGHT * scale)))
        if scaled_canvas is None or scaled_canvas_size != scaled_size:
            scaled_canvas = pygame.Surface(scaled_size)
            scaled_canvas_size = scaled_size
        pygame.transform.scale(canvas, scaled_size, scaled_canvas)
        window.blit(scaled_canvas, ((ww - scaled_size[0]) // 2, (wh - scaled_size[1]) // 2))
        pygame.display.flip()
        if not game_ready:
            notify_browser_ready()
            game_ready = True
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
