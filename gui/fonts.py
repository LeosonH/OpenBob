"""Shared font cache."""
from functools import lru_cache

import pygame


@lru_cache(maxsize=None)
def get_font(size: int) -> pygame.font.Font:
    """Get the default font at a size, loading each size from disk only once."""
    return pygame.font.Font(None, size)


@lru_cache(maxsize=256)
def render_text(text: str, size: int, color: tuple) -> pygame.Surface:
    """Render text once and reuse it. Don't draw on the returned surface."""
    return get_font(size).render(text, True, color)
