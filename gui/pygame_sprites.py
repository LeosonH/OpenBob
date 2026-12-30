"""Pygame sprite classes for the house view."""
import math
import random
from functools import lru_cache

import pygame

from gui.fonts import get_font, render_text
from gui.scene import PIXEL, create_door, create_panel, enlarge
from gui.sprite_loader import CharacterSpriteManager


@lru_cache(maxsize=None)
def _get_shadow(width):
    """Get a soft shadow for a character's feet (width in art pixels)."""
    art = pygame.Surface((width, 4), pygame.SRCALPHA)
    pygame.draw.rect(art, (50, 24, 30, 80), (1, 0, width - 2, 4))
    pygame.draw.rect(art, (50, 24, 30, 80), (0, 1, width, 2))
    return enlarge(art)


class Persona(pygame.sprite.Sprite):
    """A persona sprite representing an app/window."""

    # Class-level sprite manager (shared across all personas)
    _sprite_manager = None

    @classmethod
    def initialize_sprites(cls, sprite_sheet_path):
        """Initialize the sprite manager for all personas.

        Args:
            sprite_sheet_path: Path to the sprite sheet file
        """
        cls._sprite_manager = CharacterSpriteManager(sprite_sheet_path, scale=3.0)

    @classmethod
    def get_character_sprite(cls, app_name):
        """Get a small picture of an app's character (None without the sprite sheet)."""
        if cls._sprite_manager is None:
            return None
        return cls._sprite_manager.get_character(app_name)['icon']

    def __init__(self, emoji, name, pos, speech_text=None, app_name=None):
        """Initialize persona sprite.

        Args:
            emoji: Emoji character to display (or sprite identifier)
            name: Persona name
            pos: Starting position (x, y)
            speech_text: Optional speech bubble text
            app_name: App this persona stands for (decides its character)
        """
        super().__init__()
        self.emoji = emoji  # Keep for backwards compatibility
        self.name = name
        self.pos = list(pos)
        self.target_pos = list(pos)

        # Get character sprite from manager
        if self._sprite_manager:
            self.character_data = self._sprite_manager.get_character(app_name or name)
            self.use_sprites = True
        else:
            # Fallback to emoji if sprites not initialized
            self.use_sprites = False
            self.character_data = None

        # Animation state
        self.bob_time = random.random() * math.pi * 2  # Random start phase
        self.is_moving = False
        self.walk_frame = 0
        self.walk_speed = 0
        self.last_step_time = 0

        # Direction for walking animation
        self.facing_right = True

        # Speech bubble
        self.speech_text = None
        self.speech_bubble = None
        self.set_speech(speech_text)

        # Movement animation
        self.move_progress = 1.0  # 0.0 to 1.0
        self.start_pos = list(pos)

        # Active glow effect
        self.is_active = False
        self.glow_emission_timer = 0  # Timer for controlled glow particle emission
        self.glow_emission_interval = 0.2  # Emit every 0.2 seconds (~5 particles/sec)

        # Font caching for performance
        self._emoji_font_cache = {}  # Cache emoji fonts by size
        self._name_surface_cache = None  # Cache rendered name label
        self.window_count = 1  # Windows this persona stands for (shown as a badge)
        self._badge_cache = None
        self._badge_cache_count = None

        # Napping (long-idle apps doze off and show floating "z"s)
        self.is_napping = False
        self.is_sitting = False  # On the sofa
        self.next_blink = random.uniform(1, 6)  # Seconds until the next blink
        self._drawn_frame = None

        self.render()

    @property
    def base_y(self):
        """Where the feet touch the floor, for drawing nearer things on top."""
        return self.pos[1] + 9

    def _get_frame(self):
        """Pick the animation frame for what the persona is doing.

        Returns:
            Frame name, without the "_active" suffix
        """
        if self.is_moving:
            return ('walk_0', 'idle', 'walk_1', 'idle')[int(self.walk_frame) % 4]
        if self.is_napping and not self.is_sitting:
            return 'lie'
        eyes = 'blink' if self.is_napping or self.next_blink < 0 else 'idle'
        speed = 0.35 if self.is_napping else 0.6
        breath = '_low' if math.sin(self.bob_time * speed) > 0 else ''
        return ('sit_' if self.is_sitting else '') + eyes + breath

    def render(self):
        """Draw the character and its shadow (names are drawn by draw_overlay)."""
        if not self.use_sprites:
            self._render_emoji()
            return

        frame = self._get_frame()
        drawn = (frame, self.is_active, self.facing_right)
        if drawn != self._drawn_frame:
            self._drawn_frame = drawn
            sprite = self.character_data[frame + ('_active' if self.is_active else '')]
            if not self.facing_right:
                sprite = pygame.transform.flip(sprite, True, False)
            self.image = pygame.Surface((100, 100), pygame.SRCALPHA)
            feet = 62  # Bottom of the outline within the image
            if not self.is_sitting or self.is_moving:
                self.image.blit(_get_shadow(18 if frame == 'lie' else 12), (50 - (27 if frame == 'lie' else 18), feet - 9))
            self.image.blit(sprite, sprite.get_rect(midbottom=(50, feet)))
        self.rect = self.image.get_rect(center=self.pos)

    def _render_emoji(self):
        """Draw an emoji instead, when the sprite sheet is missing."""
        self.image = pygame.Surface((100, 100), pygame.SRCALPHA)
        if 48 not in self._emoji_font_cache:
            self._emoji_font_cache[48] = pygame.font.SysFont('segoeuiemoji,applesymbolsbook,notocoloremoji', 48)
        emoji = self._emoji_font_cache[48].render(self.emoji, True, (0, 0, 0))
        self.image.blit(_get_shadow(12), (32, 53))
        self.image.blit(emoji, emoji.get_rect(center=(50, 35 + math.sin(self.bob_time) * 2)))
        self.rect = self.image.get_rect(center=self.pos)

    def draw_overlay(self, screen):
        """Draw the name, window badge and "z"s, which stay bright at night."""
        if self._name_surface_cache is None:
            text = render_text(self.name, 17, (66, 44, 46))
            tag = create_panel((text.get_width() + 10, 18), (250, 240, 218), (250, 240, 218))
            tag.blit(text, text.get_rect(center=(tag.get_width() // 2, tag.get_height() // 2 + 1)))
            self._name_surface_cache = tag
        x, y = self.pos
        screen.blit(self._name_surface_cache, self._name_surface_cache.get_rect(center=(x, y + 23)))
        if self.window_count > 1:
            self._draw_window_badge(screen)
        if self.is_napping and not self.is_moving:
            self._draw_zzz(screen)

    def _draw_window_badge(self, screen):
        """Draw a notification-style badge with the window count at the top right."""
        if self._badge_cache is None or self._badge_cache_count != self.window_count:
            text = render_text(str(self.window_count) if self.window_count < 100 else "99+", 17, (255, 255, 255))
            badge = create_panel((max(21, text.get_width() + 12), 21), (214, 66, 60), (110, 30, 40))
            badge.blit(text, text.get_rect(center=(badge.get_width() // 2, badge.get_height() // 2 + 1)))
            self._badge_cache = badge
            self._badge_cache_count = self.window_count
        screen.blit(self._badge_cache, self._badge_cache.get_rect(center=(self.pos[0] + 25, self.pos[1] - 34)))

    def _draw_zzz(self, screen):
        """Draw "z"s drifting up from a napping persona's head."""
        lying = not self.is_sitting
        for i in range(3):
            # Each z rises and fades on a staggered 3-second loop
            phase = (self.bob_time / 9.0 + i / 3.0) % 1.0
            z_surf = render_text("z" if i % 2 == 0 else "Z", 22, (232, 236, 255))
            shade = render_text("z" if i % 2 == 0 else "Z", 22, (52, 52, 96))
            x = self.pos[0] - 22 - i * 6 + math.sin(phase * math.pi * 2) * 3
            y = self.pos[1] - (34 if lying else 40) - phase * 20
            for surface, offset in ((shade, 1), (z_surf, 0)):
                surface.set_alpha(int(255 * (1.0 - phase)))
                screen.blit(surface, (x + offset, y + offset))

    def set_target(self, target_pos):
        """Set movement target with animation.

        Args:
            target_pos: Target position (x, y)
        """
        self.target_pos = list(target_pos)
        self.start_pos = list(self.pos)
        self.move_progress = 0.0
        self.is_moving = True

    def set_speech(self, text):
        """Set speech bubble text.

        Args:
            text: Speech text or None to remove
        """
        self.speech_text = text
        if text and not self.speech_bubble:
            self.speech_bubble = SpeechBubble(text, (self.pos[0], self.pos[1] - 44))
        elif not text and self.speech_bubble:
            self.speech_bubble.kill()
            self.speech_bubble = None
        elif text and self.speech_bubble:
            self.speech_bubble.set_text(text)

    def update(self, dt, emit_dust_callback=None):
        """Update sprite animation.

        Args:
            dt: Delta time in seconds
            emit_dust_callback: Optional callback to emit dust particles

        Returns:
            bool: True if active glow particle should be emitted this frame
        """
        # Bob animation
        self.bob_time += dt * 3

        # Blinking: eyes stay closed for the last moment of each countdown
        self.next_blink -= dt
        if self.next_blink < -0.14:
            self.next_blink = random.uniform(2, 6)

        # Glow animation and emission timer for active personas
        should_emit_glow = False
        if self.is_active:
            self.glow_emission_timer += dt
            if self.glow_emission_timer >= self.glow_emission_interval:
                should_emit_glow = True
                self.glow_emission_timer = 0

        # Movement animation with easing
        if self.is_moving:
            old_pos = list(self.pos)

            self.move_progress += dt * 0.3  # Much slower walking speed
            if self.move_progress >= 1.0:
                self.move_progress = 1.0
                self.is_moving = False
                self.walk_speed = 0

            # Ease in-out
            t = self.move_progress
            eased_t = t * t * (3.0 - 2.0 * t)

            # Interpolate position
            self.pos[0] = self.start_pos[0] + (self.target_pos[0] - self.start_pos[0]) * eased_t
            self.pos[1] = self.start_pos[1] + (self.target_pos[1] - self.start_pos[1]) * eased_t

            # Calculate walk speed and direction
            dx = self.pos[0] - old_pos[0]
            dy = self.pos[1] - old_pos[1]
            self.walk_speed = (dx * dx + dy * dy) ** 0.5

            # Update facing direction
            if abs(dx) > 0.1:
                self.facing_right = dx > 0

            # Walk animation
            if self.walk_speed > 0.5:
                self.walk_frame += dt * 8

                # Emit dust particles occasionally while walking (much less frequent)
                if emit_dust_callback and int(self.walk_frame * 0.3) != int(self.last_step_time * 0.3):
                    emit_dust_callback((self.pos[0], self.pos[1] + 8))
                    self.last_step_time = self.walk_frame

        # Update speech bubble position
        if self.speech_bubble:
            self.speech_bubble.update_position((self.pos[0], self.pos[1] - 44))

        self.render()
        return should_emit_glow


class SpeechBubble(pygame.sprite.Sprite):
    """A speech bubble for personas."""

    def __init__(self, text, pos):
        """Initialize speech bubble.

        Args:
            text: Text to display
            pos: Position (x, y) above persona
        """
        super().__init__()
        self.text = text
        self.pos = list(pos)
        self.render()

    def set_text(self, text):
        """Change bubble text.

        Args:
            text: New text
        """
        self.text = text
        self.render()

    def update_position(self, pos):
        """Update bubble position, keeping it on screen.

        Args:
            pos: Where the tail points (x, y)
        """
        self.pos = list(pos)
        self.rect.midbottom = self.pos
        self.rect.clamp_ip(pygame.Rect(6, 6, 888, 588))

    def render(self):
        """Render the speech bubble."""
        # Wrap long lines
        font = get_font(20)
        lines, line = [], ""
        for word in self.text.split():
            longer = f"{line} {word}".strip()
            if line and font.size(longer)[0] > 170:
                lines.append(line)
                line = word
            else:
                line = longer
        lines.append(line)

        width = max(font.size(line)[0] for line in lines) + 24
        bubble = create_panel((width, len(lines) * 17 + 15), (255, 252, 242), (66, 44, 46), shade=(226, 212, 190))
        for i, line in enumerate(lines):
            text = render_text(line, 20, (56, 38, 42))
            bubble.blit(text, text.get_rect(center=(bubble.get_width() // 2, 16 + i * 17)))

        # Tail: three shrinking steps that open into the bubble
        w, h = bubble.get_size()
        self.image = pygame.Surface((w, h + 9), pygame.SRCALPHA)
        self.image.blit(bubble, (0, 0))
        middle = w // 2 // PIXEL * PIXEL
        for step, half in enumerate((2, 1, 0)):
            y = h - 3 + step * PIXEL
            self.image.fill((66, 44, 46), (middle - (half + 1) * PIXEL, y, (half * 2 + 3) * PIXEL, PIXEL))
            self.image.fill((255, 252, 242), (middle - half * PIXEL, y, (half * 2 + 1) * PIXEL, PIXEL))
        self.image.fill((66, 44, 46), (middle, h + 6, PIXEL, PIXEL))
        self.rect = self.image.get_rect()
        self.update_position(self.pos)


class Door(pygame.sprite.Sprite):
    """An animated door sprite."""

    def __init__(self, pos):
        """Initialize door.

        Args:
            pos: Position (x, y) of door top-left
        """
        super().__init__()
        self.pos = pos
        self.is_open = False
        self.open_progress = 0.0  # 0.0 = closed, 1.0 = open
        self.target_progress = 0.0
        self.render()

    def open(self):
        """Start opening animation."""
        self.target_progress = 1.0

    def close(self):
        """Start closing animation."""
        self.target_progress = 0.0

    def render(self):
        """Render the door."""
        self.image = create_door(self.open_progress)
        self.rect = self.image.get_rect(topleft=self.pos)

    def update(self, dt):
        """Update door animation.

        Args:
            dt: Delta time in seconds
        """
        # Animate toward target
        if abs(self.open_progress - self.target_progress) > 0.01:
            direction = 1 if self.target_progress > self.open_progress else -1
            self.open_progress += direction * dt * 3  # Speed
            self.open_progress = max(0.0, min(1.0, self.open_progress))
            self.render()

        self.is_open = self.open_progress > 0.5
