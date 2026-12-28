"""Pygame sprite classes for the house view."""
import pygame
import random
import math
from gui.fonts import get_font, render_text
from gui.sprite_loader import CharacterSpriteManager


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
        """Get an app's character sprite (None if the sprite sheet isn't loaded)."""
        if cls._sprite_manager is None:
            return None
        return cls._sprite_manager.get_character(app_name)['idle']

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
            # Store the single sprite for this character (no animation to prevent blinking)
            self.character_sprite = self.character_data['idle']
            self.use_sprites = True

            # Cache for flipped version
            self._cached_sprite = None
            self._cached_facing_right = True
        else:
            # Fallback to emoji if sprites not initialized
            self.use_sprites = False
            self.character_data = None
            self.character_sprite = None

        # Animation state
        self.bob_time = random.random() * math.pi * 2  # Random start phase
        self.scale_pulse = 0
        self.is_moving = False
        self.walk_frame = 0
        self.walk_speed = 0
        self.last_step_time = 0

        # Direction for walking animation
        self.facing_right = True

        # Speech bubble
        self.speech_text = speech_text
        self.speech_bubble = None

        # Movement animation
        self.move_progress = 1.0  # 0.0 to 1.0
        self.start_pos = list(pos)

        # Active glow effect
        self.is_active = False
        self.glow_time = 0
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

        self.render()

    def render(self):
        """Render the sprite."""
        # Create surface with transparency
        self.image = pygame.Surface((100, 100), pygame.SRCALPHA)

        # Active glow effect
        if self.is_active:
            glow_radius = 45 + int(math.sin(self.glow_time) * 5)
            glow_surf = pygame.Surface((100, 100), pygame.SRCALPHA)
            for i in range(3):
                alpha = 30 - i * 10
                radius = glow_radius + i * 5
                pygame.draw.circle(glow_surf, (255, 215, 0, alpha), (50, 40), radius)
            self.image.blit(glow_surf, (0, 0))

        # Bob animation offset (more pronounced when walking, slow breathing when napping)
        if self.is_moving and self.walk_speed > 0.5:
            bob_offset = math.sin(self.walk_frame * 4) * 5
        elif self.is_napping:
            bob_offset = math.sin(self.bob_time * 0.4) * 1
        else:
            bob_offset = math.sin(self.bob_time) * 2

        # Draw shadow (ellipse at bottom)
        shadow_alpha = max(0, 100 - int(abs(bob_offset) * 10))
        shadow_surf = pygame.Surface((60, 15), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_surf, (0, 0, 0, shadow_alpha), shadow_surf.get_rect())
        self.image.blit(shadow_surf, (20, 75))

        # Draw character (sprite or emoji fallback)
        if self.use_sprites and self.character_sprite:
            # Use single sprite frame (no animation) for stability
            # Only flip if direction changed
            if self._cached_sprite is None or self._cached_facing_right != self.facing_right:
                if not self.facing_right and self.is_moving:
                    self._cached_sprite = pygame.transform.flip(self.character_sprite, True, False)
                else:
                    self._cached_sprite = self.character_sprite
                self._cached_facing_right = self.facing_right

            # Blit the stable cached sprite
            char_rect = self._cached_sprite.get_rect(center=(50, 35 + bob_offset))
            self.image.blit(self._cached_sprite, char_rect)

        else:
            # Fallback to emoji rendering
            scale = 1.0 + math.sin(self.scale_pulse) * 0.05
            font_size = int(48 * scale)

            # Use cached font or create new one
            if font_size not in self._emoji_font_cache:
                try:
                    self._emoji_font_cache[font_size] = pygame.font.SysFont('segoeuiemoji,applesymbolsbook,notocoloremoji', font_size)
                except:
                    self._emoji_font_cache[font_size] = get_font(font_size)

            font = self._emoji_font_cache[font_size]
            emoji_surf = font.render(self.emoji, True, (0, 0, 0))

            # Flip if facing left
            if not self.facing_right and self.is_moving:
                emoji_surf = pygame.transform.flip(emoji_surf, True, False)

            # Apply walking tilt
            if self.is_moving and self.walk_speed > 0.5:
                tilt = math.sin(self.walk_frame * 4) * 5
                emoji_surf = pygame.transform.rotate(emoji_surf, tilt)

            emoji_rect = emoji_surf.get_rect(center=(50, 35 + bob_offset))
            self.image.blit(emoji_surf, emoji_rect)

        # Draw name (cached since it never changes)
        if self._name_surface_cache is None:
            font_name = get_font(16)
            text_surf = font_name.render(self.name, True, (50, 50, 50))
            # Light pill behind the name so it stays readable on the rug and sofa
            pill = pygame.Surface((text_surf.get_width() + 8, text_surf.get_height() + 2), pygame.SRCALPHA)
            pygame.draw.rect(pill, (255, 250, 240, 170), pill.get_rect(), border_radius=5)
            pill.blit(text_surf, (4, 1))
            self._name_surface_cache = pill
        name_surf = self._name_surface_cache
        name_rect = name_surf.get_rect(center=(50, 65))
        self.image.blit(name_surf, name_rect)

        if self.window_count > 1:
            self._draw_window_badge()

        if self.is_napping and not self.is_moving:
            self._draw_zzz()

        self.rect = self.image.get_rect(center=self.pos)

    def _draw_window_badge(self):
        """Draw a notification-style badge with the window count at the top right."""
        if self._badge_cache is None or self._badge_cache_count != self.window_count:
            font = get_font(17)
            text = str(self.window_count) if self.window_count < 100 else "99+"
            text_surf = font.render(text, True, (255, 255, 255))
            height = 18
            width = max(height, text_surf.get_width() + 10)
            badge = pygame.Surface((width, height), pygame.SRCALPHA)
            pygame.draw.rect(badge, (205, 60, 50), badge.get_rect(), border_radius=height // 2)
            pygame.draw.rect(badge, (255, 255, 255), badge.get_rect(), 2, border_radius=height // 2)
            badge.blit(text_surf, text_surf.get_rect(center=(width / 2, height / 2 + 1)))
            self._badge_cache = badge
            self._badge_cache_count = self.window_count
        # Top-right corner of the character sprite
        self.image.blit(self._badge_cache, self._badge_cache.get_rect(center=(74, 14)))

    def _draw_zzz(self):
        """Draw "z"s drifting up from a napping persona's head."""
        for i in range(3):
            # Each z rises and fades on a staggered 3-second loop
            phase = (self.bob_time / 9.0 + i / 3.0) % 1.0
            alpha = int(255 * (1.0 - phase))
            z_surf = render_text("z" if i % 2 == 0 else "Z", 22, (70, 90, 160))
            z_surf.set_alpha(alpha)
            x = 30 - i * 6 + math.sin(phase * math.pi * 2) * 3
            y = 18 - phase * 18
            self.image.blit(z_surf, (x, y))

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
            self.speech_bubble = SpeechBubble(text, self.pos)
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

        # Scale pulse (subtle breathing effect)
        self.scale_pulse += dt * 2

        # Glow animation and emission timer for active personas
        should_emit_glow = False
        if self.is_active:
            self.glow_time += dt * 4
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
                    emit_dust_callback((self.pos[0], self.pos[1] + 30))
                    self.last_step_time = self.walk_frame

        # Update speech bubble position
        if self.speech_bubble:
            self.speech_bubble.update_position((self.pos[0], self.pos[1] - 50))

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
        """Update bubble position.

        Args:
            pos: New position (x, y)
        """
        self.pos = list(pos)
        self.rect.center = self.pos

    def render(self):
        """Render the speech bubble."""
        # Create text surface
        font = get_font(20)
        text_surf = font.render(self.text, True, (0, 0, 0))

        # Calculate bubble size
        padding = 15
        width = min(200, text_surf.get_width() + padding * 2)
        height = 45

        # Create bubble surface with alpha
        self.image = pygame.Surface((width, height + 15), pygame.SRCALPHA)

        # Draw shadow
        shadow_rect = pygame.Rect(3, 3, width, height)
        pygame.draw.ellipse(self.image, (0, 0, 0, 80), shadow_rect)

        # Draw white bubble
        bubble_rect = pygame.Rect(0, 0, width, height)
        pygame.draw.ellipse(self.image, (255, 255, 255, 255), bubble_rect)
        pygame.draw.ellipse(self.image, (100, 100, 100, 255), bubble_rect, 2)

        # Draw pointer (triangle)
        pointer = [
            (width // 2 - 8, height),
            (width // 2 + 8, height),
            (width // 2, height + 12)
        ]
        pygame.draw.polygon(self.image, (255, 255, 255, 255), pointer)
        pygame.draw.lines(self.image, (100, 100, 100, 255), False,
                         [pointer[0], pointer[2], pointer[1]], 2)

        # Draw text (wrap if needed)
        words = self.text.split()
        lines = []
        current_line = []
        for word in words:
            test_line = ' '.join(current_line + [word])
            test_surf = font.render(test_line, True, (0, 0, 0))
            if test_surf.get_width() <= width - padding * 2:
                current_line.append(word)
            else:
                if current_line:
                    lines.append(' '.join(current_line))
                current_line = [word]
        if current_line:
            lines.append(' '.join(current_line))

        # Blit text lines
        y_offset = (height - len(lines) * 20) // 2
        for i, line in enumerate(lines):
            line_surf = font.render(line, True, (0, 0, 0))
            line_rect = line_surf.get_rect(center=(width // 2, y_offset + i * 20 + 10))
            self.image.blit(line_surf, line_rect)

        self.rect = self.image.get_rect(center=self.pos)


class Door(pygame.sprite.Sprite):
    """An animated door sprite."""

    def __init__(self, pos):
        """Initialize door.

        Args:
            pos: Position (x, y) of door top-left
        """
        super().__init__()
        self.pos = pos
        self.width = 40
        self.height = 80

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
        self.image = pygame.Surface((self.width + 50, self.height + 10), pygame.SRCALPHA)

        x_base = 5
        y_base = 5

        # Draw door frame
        frame_rect = pygame.Rect(x_base - 5, y_base - 5,
                                self.width + 10, self.height + 10)
        pygame.draw.rect(self.image, (101, 67, 33), frame_rect, 3)

        if self.open_progress < 0.1:
            # Door closed
            door_rect = pygame.Rect(x_base, y_base, self.width, self.height)
            pygame.draw.rect(self.image, (139, 90, 43), door_rect)
            pygame.draw.rect(self.image, (101, 67, 33), door_rect, 2)

            # Door panels
            panel1 = pygame.Rect(x_base + 5, y_base + 10,
                               self.width - 10, self.height // 2 - 15)
            panel2 = pygame.Rect(x_base + 5, y_base + self.height // 2 + 5,
                               self.width - 10, self.height // 2 - 15)
            pygame.draw.rect(self.image, (101, 67, 33), panel1, 2)
            pygame.draw.rect(self.image, (101, 67, 33), panel2, 2)

            # Door knob
            knob_pos = (x_base + self.width - 8, y_base + self.height // 2)
            pygame.draw.circle(self.image, (255, 215, 0), knob_pos, 4)
        else:
            # Door opening/open
            # Show dark interior
            interior_rect = pygame.Rect(x_base, y_base, self.width, self.height)
            pygame.draw.rect(self.image, (30, 30, 30), interior_rect)

            # Door panel sliding to the side
            door_offset = int(self.open_progress * 35)
            door_rect = pygame.Rect(x_base - door_offset, y_base,
                                   self.width, self.height)
            pygame.draw.rect(self.image, (139, 90, 43), door_rect)
            pygame.draw.rect(self.image, (101, 67, 33), door_rect, 2)

            # Knob on open door
            knob_pos = (x_base - door_offset + 5, y_base + self.height // 2)
            pygame.draw.circle(self.image, (255, 215, 0), knob_pos, 4)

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
