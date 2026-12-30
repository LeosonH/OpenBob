"""Pixel art for the room.

Everything here is drawn on a small canvas and enlarged PIXEL times, the same
as the characters, so the whole scene shares one pixel grid. Coordinates in
this file are art pixels; multiply by PIXEL for screen pixels.
"""
import random

import pygame

PIXEL = 3
CANVAS = (300, 200)

# Room layout
FRAME = pygame.Rect(14, 6, 272, 164)    # Outer edge of the house
ROOM = pygame.Rect(17, 9, 266, 158)     # Inside the frame
FLOOR_TOP = 52                          # Where the back wall meets the floor
DOOR = pygame.Rect(26, 17, 20, 35)
SOFA = pygame.Rect(62, 42, 76, 26)
WINDOWS = [pygame.Rect(82, 14, 36, 23), pygame.Rect(184, 14, 36, 23)]
SHELF = pygame.Rect(152, 15, 25, 45)
FLOOR_LAMP = (145, 27)                  # Center of the shade
DESK = pygame.Rect(186, 78, 84, 23)     # Drawn in front of whoever works there
DESK_SEATS = [228, 203, 253]            # x centers, best seat first
SOFA_SEATS = [78, 100, 122]
DESK_LAMP = (264, 69)
RUG = pygame.Rect(92, 98, 82, 48)

# Colors
BACKDROP = (46, 38, 52)
OUTLINE = (58, 38, 42)
WOOD_DARK = (92, 58, 48)
WOOD = (138, 88, 60)
WOOD_LIGHT = (176, 120, 78)
CREAM = (240, 224, 192)
CREAM_SHADE = (208, 186, 154)


def enlarge(surface):
    """Scale art pixels up to screen pixels."""
    w, h = surface.get_size()
    return pygame.transform.scale(surface, (w * PIXEL, h * PIXEL))


def create_panel(size, fill, border, shade=None):
    """Create a box with stepped pixel corners.

    Args:
        size: (width, height) in screen pixels, rounded up to the pixel grid
        fill: Inside color
        border: Edge color
        shade: Optional color for a darker strip along the bottom

    Returns:
        Surface with a transparent background
    """
    w, h = (-(-side // PIXEL) for side in size)
    art = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(art, border, (1, 0, w - 2, h))
    pygame.draw.rect(art, border, (0, 1, w, h - 2))
    pygame.draw.rect(art, fill, (1, 1, w - 2, h - 2))
    if shade:
        pygame.draw.rect(art, shade, (1, h - 2, w - 2, 1))
    for x, y in ((1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2)):
        art.set_at((x, y), border)
    return enlarge(art)


def _mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def _shift(color, amount):
    return tuple(max(0, min(255, c + amount)) for c in color)


def _draw_wall(art):
    """Wallpaper, molding and wainscot."""
    wall = (134, 162, 154)
    pygame.draw.rect(art, wall, (ROOM.x, ROOM.y, ROOM.w, FLOOR_TOP - ROOM.y))
    for x in range(ROOM.x + 3, ROOM.right, 8):
        pygame.draw.line(art, _shift(wall, -8), (x, ROOM.y), (x, FLOOR_TOP - 1))
        for y in range(ROOM.y + 6 + (x // 8 % 2) * 4, FLOOR_TOP - 12, 8):
            art.set_at((x + 4, y), _shift(wall, 14))
    pygame.draw.rect(art, CREAM, (ROOM.x, ROOM.y, ROOM.w, 2))
    pygame.draw.rect(art, CREAM_SHADE, (ROOM.x, ROOM.y + 2, ROOM.w, 1))

    top = FLOOR_TOP - 11
    pygame.draw.rect(art, WOOD, (ROOM.x, top, ROOM.w, 11))
    pygame.draw.rect(art, WOOD_LIGHT, (ROOM.x, top, ROOM.w, 1))
    for x in range(ROOM.x + 5, ROOM.right, 14):
        pygame.draw.rect(art, _shift(WOOD, -14), (x, top + 3, 10, 5), 1)
    pygame.draw.rect(art, WOOD_DARK, (ROOM.x, FLOOR_TOP - 1, ROOM.w, 1))


def _draw_floor(art):
    """Calm wooden planks that don't compete with the characters."""
    rng = random.Random(11)
    base = (198, 150, 104)
    for row, y in enumerate(range(FLOOR_TOP, ROOM.bottom, 9)):
        height = min(9, ROOM.bottom - y)
        x = ROOM.x - rng.randint(0, 30)
        while x < ROOM.right:
            width = rng.randint(34, 58)
            left, right = max(x, ROOM.x), min(x + width, ROOM.right)
            tone = _shift(base, rng.choice((-7, -3, 0, 4)))
            pygame.draw.rect(art, tone, (left, y, right - left, height))
            pygame.draw.line(art, _shift(tone, 9), (left, y), (right - 1, y))
            for _ in range(2):
                gx, gy = rng.randint(left, right), y + rng.randint(3, 6)
                if gy < y + height - 1:
                    pygame.draw.line(art, _shift(tone, -9), (gx, gy), (min(gx + rng.randint(3, 9), right - 1), gy))
            if ROOM.x < x:
                pygame.draw.line(art, _shift(base, -26), (x, y), (x, y + height - 1))
            x += width
        pygame.draw.line(art, _shift(base, -26), (ROOM.x, y + height - 1), (ROOM.right - 1, y + height - 1))
    # Soft shadow where the wall meets the floor
    for i, alpha in enumerate((70, 45, 25)):
        strip = pygame.Surface((ROOM.w, 1), pygame.SRCALPHA)
        strip.fill((60, 30, 30, alpha))
        art.blit(strip, (ROOM.x, FLOOR_TOP + i))


def _draw_sunlight(art, darkness):
    """Patches of daylight falling through the windows onto the floor."""
    alpha = int(62 * (1 - min(1.0, darkness * 1.6)))
    if alpha <= 0:
        return
    light = pygame.Surface(CANVAS, pygame.SRCALPHA)
    for window in WINDOWS:
        for pane in (0, 1):
            x = window.x + 1 + pane * 18
            pygame.draw.polygon(light, (255, 240, 190, alpha), [
                (x + 14, FLOOR_TOP + 18), (x + 29, FLOOR_TOP + 18), (x + 49, FLOOR_TOP + 46), (x + 34, FLOOR_TOP + 46)])
    art.blit(light, (0, 0))


def _draw_window(art, rect, darkness, seed):
    """A window with curtains, showing the sky for the time of day."""
    rng = random.Random(seed)
    day, dusk, night = ((126, 190, 232), (206, 232, 240)), ((112, 96, 150), (246, 170, 120)), ((24, 28, 62), (54, 58, 104))
    if darkness < 0.5:
        top, bottom = (_mix(day[i], dusk[i], darkness * 2) for i in (0, 1))
    else:
        top, bottom = (_mix(dusk[i], night[i], darkness * 2 - 1) for i in (0, 1))
    for i in range(rect.h):
        pygame.draw.line(art, _mix(top, bottom, i // 3 * 3 / rect.h), (rect.x, rect.y + i), (rect.right - 1, rect.y + i))

    if darkness > 0.6:
        for _ in range(12):
            art.set_at((rng.randint(rect.x + 5, rect.right - 6), rng.randint(rect.y + 2, rect.y + 13)), (226, 226, 240))
        if seed == 0:
            moon = pygame.Rect(rect.x + 23, rect.y + 2, 5, 5)
            pygame.draw.rect(art, (244, 238, 206), moon.inflate(0, -2))
            pygame.draw.rect(art, (244, 238, 206), moon.inflate(-2, 0))
            art.set_at((moon.x + 1, moon.y + 2), (216, 208, 180))
            art.set_at((moon.x + 3, moon.y + 3), (216, 208, 180))
    else:
        cloud = _mix((255, 255, 255), bottom, darkness * 1.4)
        for cx, cy in ((rng.randint(8, 13), 6), (rng.randint(22, 27), 10)):
            pygame.draw.rect(art, cloud, (rect.x + cx - 3, rect.y + cy, 8, 2))
            pygame.draw.rect(art, cloud, (rect.x + cx - 1, rect.y + cy - 1, 4, 1))
    # Hills
    art.set_clip(rect)
    hill = _mix((112, 164, 104), (26, 36, 56), darkness)
    pygame.draw.ellipse(art, _shift(hill, 14), (rect.x + 10, rect.bottom - 7, 40, 16))
    pygame.draw.ellipse(art, hill, (rect.x - 10, rect.bottom - 5, 36, 14))

    art.set_clip(None)

    # Frame and sill
    pygame.draw.rect(art, CREAM, rect.inflate(4, 4), 2)
    pygame.draw.rect(art, CREAM, (rect.centerx - 1, rect.y, 2, rect.h))
    pygame.draw.rect(art, CREAM, (rect.x, rect.y + 10, rect.w, 1))
    pygame.draw.rect(art, OUTLINE, rect.inflate(6, 6), 1)
    pygame.draw.rect(art, CREAM, (rect.x - 4, rect.bottom + 2, rect.w + 8, 2))
    pygame.draw.rect(art, CREAM_SHADE, (rect.x - 4, rect.bottom + 4, rect.w + 8, 1))
    # Curtains
    cloth = (196, 92, 80)
    for side in (0, 1):
        for i, width in enumerate((7, 7, 6, 6, 5, 5, 4, 4, 4, 5, 5, 5, 5)):
            y = rect.y - 1 + i * 2
            x = rect.x - 3 if side == 0 else rect.right + 3 - width
            pygame.draw.rect(art, cloth, (x, y, width, 2))
            for fold in range(1, width, 3):
                art.fill(_shift(cloth, -24), (x + fold, y, 1, 2))
    pygame.draw.rect(art, WOOD_DARK, (rect.x - 5, rect.y - 3, rect.w + 10, 2))


def _draw_sofa(art):
    x, y, w, h = SOFA
    cloth, dark, light = (76, 104, 142), (54, 74, 108), (104, 136, 172)
    pygame.draw.rect(art, (60, 34, 34), (x + 2, y + h - 1, w - 4, 2))
    pygame.draw.rect(art, OUTLINE, (x + 1, y, w - 2, h - 3))
    pygame.draw.rect(art, OUTLINE, (x, y + 6, w, h - 9))
    pygame.draw.rect(art, cloth, (x + 2, y + 1, w - 4, 12))           # Back
    pygame.draw.rect(art, light, (x + 3, y + 1, w - 6, 1))
    for i in range(3):                                                 # Seat cushions
        cx = x + 5 + i * 22
        pygame.draw.rect(art, dark, (cx, y + 2, 1, 11))
        pygame.draw.rect(art, light, (cx + 1, y + 13, 21, 5))
        pygame.draw.rect(art, _shift(light, 14), (cx + 1, y + 13, 21, 1))
        pygame.draw.rect(art, dark, (cx, y + 13, 1, 5))
    pygame.draw.rect(art, cloth, (x + 5, y + 18, w - 10, 4))          # Front
    pygame.draw.rect(art, dark, (x + 5, y + 18, w - 10, 1))
    for ax in (x + 1, x + w - 6):                                      # Arms
        pygame.draw.rect(art, cloth, (ax, y + 7, 5, 15))
        pygame.draw.rect(art, light, (ax, y + 7, 5, 2))
    for lx in (x + 3, x + w - 6):
        pygame.draw.rect(art, WOOD_DARK, (lx, y + h - 3, 3, 2))


def _draw_bookshelf(art):
    x, y, w, h = SHELF
    rng = random.Random(4)
    colors = [(188, 78, 70), (84, 128, 150), (214, 166, 84), (108, 146, 98), (142, 104, 150), (222, 204, 172)]
    pygame.draw.rect(art, OUTLINE, (x - 1, y - 1, w + 2, h + 2))
    pygame.draw.rect(art, WOOD, SHELF)
    pygame.draw.rect(art, WOOD_LIGHT, (x, y, w, 1))
    for shelf in range(4):
        sy = y + 2 + shelf * 11
        pygame.draw.rect(art, (74, 46, 42), (x + 2, sy, w - 4, 9))
        bx = x + 3
        while bx < x + w - 4:
            width, height = rng.choice((2, 2, 3)), rng.randint(5, 8)
            if bx + width > x + w - 2:
                break
            if rng.random() < 0.13:
                bx += 3
                continue
            color = rng.choice(colors)
            pygame.draw.rect(art, color, (bx, sy + 9 - height, width, height))
            art.fill(_shift(color, 26), (bx, sy + 9 - height, 1, height))
            bx += width
        pygame.draw.rect(art, WOOD_LIGHT, (x + 1, sy + 9, w - 2, 1))


def _draw_floor_lamp(art, darkness):
    x, y = FLOOR_LAMP
    pygame.draw.rect(art, (84, 72, 78), (x, y + 3, 1, 34))
    pygame.draw.rect(art, (84, 72, 78), (x - 3, y + 37, 7, 2))
    shade = _mix((224, 200, 150), (255, 236, 170), min(1, darkness * 2))
    pygame.draw.polygon(art, OUTLINE, [(x - 4, y - 5), (x + 4, y - 5), (x + 6, y + 4), (x - 6, y + 4)])
    pygame.draw.polygon(art, shade, [(x - 3, y - 4), (x + 3, y - 4), (x + 5, y + 3), (x - 5, y + 3)])
    pygame.draw.line(art, _shift(shade, 20), (x - 2, y - 3), (x - 3, y + 2))


def _draw_plant(art, x, base, tall=False):
    """A potted plant standing at (x, base)."""
    greens = [(56, 104, 74), (82, 138, 88), (122, 174, 104)]
    leaves = [(-7, 0), (7, -1), (-5, -6), (6, -7), (-2, -10), (3, -12), (0, -4)] if tall else [(-5, 0), (5, 0), (-3, -4), (4, -5), (0, -6)]
    top = base - (10 if tall else 9)
    for depth, green in enumerate(greens):
        for lx, ly in leaves:
            size = 5 - depth
            pygame.draw.ellipse(art, green, (x + lx - size + 1, top + ly - 4 + (0 if depth else 1), size * 2 - 1, size + (2 if tall else 1)))
    pygame.draw.rect(art, OUTLINE, (x - 5, base - 9, 11, 9))
    pygame.draw.rect(art, (190, 104, 74), (x - 4, base - 8, 9, 7))
    pygame.draw.rect(art, (216, 134, 96), (x - 4, base - 8, 9, 2))
    pygame.draw.rect(art, (160, 82, 62), (x + 3, base - 6, 2, 5))


def _draw_picture(art, x, y, w, h, colors):
    pygame.draw.rect(art, OUTLINE, (x - 1, y - 1, w + 2, h + 2))
    pygame.draw.rect(art, WOOD_LIGHT, (x, y, w, h))
    sky, sun, land = colors
    pygame.draw.rect(art, sky, (x + 1, y + 1, w - 2, h - 2))
    pygame.draw.rect(art, sun, (x + w // 2, y + 2, 3, 3))
    for i in range(w - 2):
        rise = 3 + (i * 5 // w) % 3
        pygame.draw.line(art, land, (x + 1 + i, y + h - 1 - rise), (x + 1 + i, y + h - 2))


def _draw_rug(art):
    x, y, w, h = RUG
    red, dark, gold = (158, 72, 68), (126, 52, 58), (222, 178, 112)
    for i in range(y + 1, y + h - 1, 2):
        art.fill(CREAM, (x - 2, i, 2, 1))
        art.fill(CREAM, (x + w, i, 2, 1))
    pygame.draw.rect(art, dark, RUG)
    pygame.draw.rect(art, gold, RUG.inflate(-4, -4), 1)
    pygame.draw.rect(art, red, RUG.inflate(-8, -8))
    for cx in range(x + 14, x + w - 8, 18):
        for cy in range(y + 12, y + h - 6, 12):
            for r, color in ((4, dark), (2, gold)):
                pygame.draw.polygon(art, color, [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)])


def create_room(darkness):
    """Draw everything that stands behind the characters.

    Args:
        darkness: 0.0 (day) to 1.0 (night), for the view through the windows

    Returns:
        Screen-sized surface
    """
    # No alpha channel: on macOS the window surface has one, and copying a
    # background with alpha 0 into it breaks transparency for everything drawn
    # on top.
    art = pygame.Surface(CANVAS, 0, 32, (0xFF0000, 0xFF00, 0xFF, 0))
    art.fill(BACKDROP)
    pygame.draw.rect(art, _shift(BACKDROP, -14), FRAME.move(2, 3))
    pygame.draw.rect(art, OUTLINE, FRAME)
    pygame.draw.rect(art, WOOD_DARK, FRAME.inflate(-2, -2))
    pygame.draw.rect(art, OUTLINE, ROOM.inflate(2, 2))

    _draw_wall(art)
    for i, window in enumerate(WINDOWS):
        _draw_window(art, window, darkness, i)
    art.set_clip(ROOM)
    _draw_floor(art)
    art.set_clip(None)
    _draw_sunlight(art, darkness)

    # Doormat, rug, then furniture against the wall
    pygame.draw.rect(art, (112, 92, 76), (DOOR.x, FLOOR_TOP + 3, DOOR.w, 7))
    pygame.draw.rect(art, (142, 120, 98), (DOOR.x + 1, FLOOR_TOP + 4, DOOR.w - 2, 5))
    _draw_rug(art)
    _draw_picture(art, 50, 20, 9, 11, ((222, 196, 160), (206, 106, 80), (96, 122, 112)))
    _draw_picture(art, 230, 16, 17, 12, ((160, 196, 206), (246, 214, 130), (98, 132, 96)))
    _draw_picture(art, 252, 19, 9, 11, ((196, 164, 190), (246, 226, 190), (112, 88, 128)))
    _draw_bookshelf(art)
    _draw_sofa(art)
    _draw_floor_lamp(art, darkness)
    _draw_plant(art, 270, 65, tall=True)
    _draw_plant(art, 30, 161, tall=True)
    _draw_plant(art, 270, 161)
    return enlarge(art)


def create_desk():
    """Draw the desk as its own piece, to go in front of whoever works at it.

    Returns:
        (surface, position on screen, y on screen where it stands)
    """
    head_room = 14  # Space above the desktop for the lamp and laptops
    art = pygame.Surface((DESK.w, DESK.h + head_room + 2), pygame.SRCALPHA)
    w, top = DESK.w, head_room
    bottom = top + DESK.h
    art.fill((40, 20, 24, 70), (2, bottom - 1, w - 4, 3))
    pygame.draw.rect(art, OUTLINE, (0, top, w, 7))
    pygame.draw.rect(art, WOOD_LIGHT, (1, top + 1, w - 2, 3))
    pygame.draw.rect(art, _shift(WOOD_LIGHT, 18), (1, top + 1, w - 2, 1))
    pygame.draw.rect(art, WOOD, (1, top + 4, w - 2, 2))
    pygame.draw.rect(art, OUTLINE, (2, top + 6, w - 4, DESK.h - 6))
    pygame.draw.rect(art, WOOD, (3, top + 7, w - 6, DESK.h - 8))
    for x in (3, w - 19):  # Drawers at both ends
        for i in range(2):
            pygame.draw.rect(art, _shift(WOOD, -18), (x + 1, top + 8 + i * 7, 14, 6), 1)
            pygame.draw.rect(art, (222, 178, 112), (x + 7, top + 10 + i * 7, 2, 1))

    for seat in DESK_SEATS:  # Laptops, seen from behind
        x = seat - DESK.x
        pygame.draw.rect(art, OUTLINE, (x - 6, top - 5, 12, 7))
        pygame.draw.rect(art, (178, 184, 196), (x - 5, top - 4, 10, 5))
        pygame.draw.rect(art, (206, 212, 222), (x - 5, top - 4, 10, 1))
        pygame.draw.rect(art, (236, 240, 246), (x - 1, top - 2, 2, 1))
        pygame.draw.rect(art, (148, 154, 168), (x - 7, top + 2, 14, 1))

    lx = DESK_LAMP[0] - DESK.x
    pygame.draw.rect(art, (70, 62, 72), (lx + 2, top - 8, 1, 10))
    pygame.draw.rect(art, (70, 62, 72), (lx - 1, top + 1, 6, 1))
    pygame.draw.polygon(art, OUTLINE, [(lx - 1, top - 12), (lx + 3, top - 12), (lx + 5, top - 6), (lx - 5, top - 6)])
    pygame.draw.polygon(art, (226, 158, 78), [(lx - 1, top - 11), (lx + 2, top - 11), (lx + 3, top - 7), (lx - 3, top - 7)])
    pygame.draw.rect(art, (224, 236, 240), (5, top - 2, 4, 4))   # Mug
    pygame.draw.rect(art, (112, 70, 56), (5, top - 2, 4, 1))
    pygame.draw.rect(art, (224, 236, 240), (4, top - 1, 1, 2))
    return enlarge(art), (DESK.x * PIXEL, (DESK.y - head_room) * PIXEL), DESK.bottom * PIXEL


def create_door(open_amount):
    """Draw the door.

    Args:
        open_amount: 0.0 (closed) to 1.0 (wide open)
    """
    w, h = DOOR.size
    art = pygame.Surface((w + 2, h + 1), pygame.SRCALPHA)
    pygame.draw.rect(art, OUTLINE, (0, 0, w + 2, h + 1))
    pygame.draw.rect(art, CREAM, (1, 1, w, h))
    pygame.draw.rect(art, CREAM_SHADE, (3, 3, w - 4, h - 2))
    inner = pygame.Rect(4, 4, w - 6, h - 3)
    pygame.draw.rect(art, (40, 30, 44), inner)
    if open_amount > 0.1:  # Light from outside
        pygame.draw.rect(art, (250, 226, 160), inner)
        pygame.draw.rect(art, (255, 244, 208), inner.inflate(-6, 0))
    width = max(3, round(inner.w * (1 - 0.8 * open_amount)))
    leaf = pygame.Rect(inner.x, inner.y, width, inner.h)
    color = (178, 84, 66)
    pygame.draw.rect(art, color, leaf)
    art.fill(_shift(color, 24), (leaf.x, leaf.y, leaf.w, 1))
    art.fill(_shift(color, -34), (leaf.right - 1, leaf.y, 1, leaf.h))
    if width > 8:
        for y, height in ((leaf.y + 3, 10), (leaf.y + 17, 11)):
            pygame.draw.rect(art, _shift(color, -26), (leaf.x + 2, y, width - 5, height), 1)
        art.fill((244, 206, 110), (leaf.right - 3, leaf.y + 15, 2, 2))
    return enlarge(art)


# Button icons, one character per art pixel
ICONS = {
    'stats': ["......##", "......##", "...##.##", "...##.##", "##.##.##", "##.##.##", "##.##.##", "########"],
    'sound': ["...#..#.", "..##...#", "####.#.#", "####.#.#", "####.#.#", "####.#.#", "..##...#", "...#..#."],
    'muted': ["...#....", "..##....", "####x..x", "####.xx.", "####.xx.", "####x..x", "..##....", "...#...."],
    'pin': ["..####..", "..####..", "...##...", "...##...", ".######.", "...##...", "...##...", "...##..."],
}


def create_icon(name, color):
    """Draw a button icon."""
    art = pygame.Surface((8, 8), pygame.SRCALPHA)
    for y, row in enumerate(ICONS[name]):
        for x, dot in enumerate(row):
            if dot != '.':
                art.set_at((x, y), color if dot == '#' else (240, 120, 100))
    return enlarge(art)
