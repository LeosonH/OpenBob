"""Day and night lighting for the house."""
from datetime import datetime

import pygame

# Hours when the light changes (24h clock)
DAWN_START, DAWN_END = 6.0, 8.0
DUSK_START, DUSK_END = 17.0, 20.0

NIGHT_TINT = (112, 116, 172)   # Everything is multiplied by this at full night
LAMP_COLOR = (255, 232, 180)
MONITOR_COLOR = (165, 190, 245)
LAMP_ON_LEVEL = 0.3            # The lamp comes on once it's this dark
LEVEL_STEPS = 40               # Rebuild the light in small steps, not every frame


def get_darkness(now: datetime) -> float:
    """Get how dark it is, from 0.0 (day) to 1.0 (night)."""
    hour = now.hour + now.minute / 60
    if hour < DAWN_START or hour >= DUSK_END:
        level = 1.0
    elif hour < DAWN_END:
        level = 1.0 - (hour - DAWN_START) / (DAWN_END - DAWN_START)
    elif hour < DUSK_START:
        level = 0.0
    else:
        level = (hour - DUSK_START) / (DUSK_END - DUSK_START)
    return round(level * LEVEL_STEPS) / LEVEL_STEPS


def _mix(a, b, t):
    """Blend two colors."""
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def _add_light(light_map, center, radius, color, strength):
    """Brighten a soft circle of a light map (never darkens it)."""
    glow = pygame.Surface((radius * 2, radius * 2), 0, light_map)
    for r in range(radius, 0, -2):
        falloff = min(1.0, (1 - r / radius) ** 1.4 * strength)
        pygame.draw.circle(glow, _mix((0, 0, 0), color, falloff), (radius, radius), r)
    light_map.blit(glow, (center[0] - radius, center[1] - radius), special_flags=pygame.BLEND_RGB_MAX)


def create_light_map(size, darkness, lamp_pos, monitor_pos):
    """Create a surface to multiply over the house to light it.

    Args:
        size: (width, height) of the lit area
        darkness: 0.0 (day) to 1.0 (night)
        lamp_pos: Desk lamp position within the area
        monitor_pos: Monitor position within the area

    Returns:
        Surface, or None in full daylight
    """
    if darkness <= 0:
        return None
    light_map = pygame.Surface(size, 0, 32, (0xFF0000, 0xFF00, 0xFF, 0))
    light_map.fill(_mix((255, 255, 255), NIGHT_TINT, darkness))
    if darkness >= LAMP_ON_LEVEL:
        _add_light(light_map, monitor_pos, 90, MONITOR_COLOR, 1.0)
        _add_light(light_map, lamp_pos, 210, LAMP_COLOR, 1.3)
    return light_map
