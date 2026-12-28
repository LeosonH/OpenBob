"""Sprite sheet loader for character sprites."""
import hashlib

import pygame

# Pieces of the Kenney sheet that characters are dressed from, as (column, row)
BODIES = [(col, row) for row in range(3) for col in range(2)] + [(0, 3)]
TROUSERS = [(3, row) for row in (0, 1, 2, 3, 5, 6, 7, 8)]
SHIRTS = [(col, row) for row in range(10) for col in range(6, 18)]
HAIR = ([(col, row) for row in (0, 1, 4, 5) for col in range(19, 27)]
        + [(col, row) for row in (8, 9) for col in range(19, 23)])
BEARDS = [(19, 3), (21, 3), (23, 3), (25, 3), (19, 7), (21, 7), (23, 7), (19, 11), (21, 11)]
HATS = [(col, row) for row in (0, 1, 2, 3, 4, 5, 6, 7, 8) for col in range(28, 32)]
HAT_CHANCE = 30    # Percent of apps that wear a hat instead of showing hair
BEARD_CHANCE = 20  # Percent of apps with a beard


class SpriteSheet:
    """Load and extract sprites from a sprite sheet."""

    def __init__(self, filepath, sprite_width=16, sprite_height=16, margin=0):
        """Initialize sprite sheet loader.

        Args:
            filepath: Path to sprite sheet image
            sprite_width: Width of each sprite in pixels
            sprite_height: Height of each sprite in pixels
            margin: Margin between sprites in pixels
        """
        self.sheet = pygame.image.load(filepath).convert_alpha()
        self.sprite_width = sprite_width
        self.sprite_height = sprite_height
        self.margin = margin

        # Calculate grid dimensions accounting for margins
        sheet_width, sheet_height = self.sheet.get_size()
        self.columns = (sheet_width + margin) // (sprite_width + margin)
        self.rows = (sheet_height + margin) // (sprite_height + margin)

    def get_sprite(self, col, row, scale=1.0):
        """Extract a single sprite from the sheet.

        Args:
            col: Column index (0-based)
            row: Row index (0-based)
            scale: Scale factor (1.0 = original size)

        Returns:
            pygame.Surface with the sprite
        """
        # Account for margin between tiles
        x = col * (self.sprite_width + self.margin)
        y = row * (self.sprite_height + self.margin)

        sprite = pygame.Surface((self.sprite_width, self.sprite_height), pygame.SRCALPHA)
        sprite.blit(self.sheet, (0, 0), (x, y, self.sprite_width, self.sprite_height))

        if scale != 1.0:
            new_width = int(self.sprite_width * scale)
            new_height = int(self.sprite_height * scale)
            sprite = pygame.transform.scale(sprite, (new_width, new_height))

        return sprite

    def get_character_set(self, row, scale=1.0):
        """Get all sprites from a row (useful for character variations).

        Args:
            row: Row index (0-based)
            scale: Scale factor

        Returns:
            List of pygame.Surface sprites
        """
        return [self.get_sprite(col, row, scale) for col in range(self.columns)]


class CharacterSpriteManager:
    """Manage character sprites for personas."""

    def __init__(self, sprite_sheet_path, scale=3.0):
        """Initialize character sprite manager.

        Args:
            sprite_sheet_path: Path to Kenney roguelike sprite sheet
            scale: Scale factor for sprites (3.0 = 48x48 pixels)
        """
        self.sprite_sheet = SpriteSheet(
            sprite_sheet_path,
            sprite_width=16,
            sprite_height=16,
            margin=1  # Kenney sprites have 1px margin
        )
        self.scale = scale

        self._characters = {}  # app name -> character

    def get_character(self, app_name):
        """Get an app's character: the same one every time, on every launch.

        The app's name decides the skin, clothes, hair and hat, so characters
        are recognizable without having to remember who got which.

        Args:
            app_name: App name, like "Slack"

        Returns:
            Dict with the 'idle' sprite
        """
        if app_name not in self._characters:
            digest = hashlib.sha256(app_name.lower().encode('utf-8')).digest()

            def pick(options, byte):
                value = int.from_bytes(digest[byte:byte + 2], 'big')
                return options[value % len(options)]

            layers = [pick(BODIES, 0), pick(TROUSERS, 2), pick(SHIRTS, 4)]
            if pick(range(100), 6) < HAT_CHANCE:
                layers.append(pick(HATS, 8))
            else:
                layers.append(pick(HAIR, 10))
            if pick(range(100), 12) < BEARD_CHANCE:
                layers.append(pick(BEARDS, 14))

            size = int(16 * self.scale)
            sprite = pygame.Surface((size, size), pygame.SRCALPHA)
            for col, row in layers:
                sprite.blit(self.sprite_sheet.get_sprite(col, row, self.scale), (0, 0))
            self._characters[app_name] = {'idle': sprite}
        return self._characters[app_name]

    def get_walking_frames(self, character_row, scale=None):
        """Get walking animation frames for a character.

        Args:
            character_row: Row index from sprite sheet
            scale: Optional scale override

        Returns:
            List of sprites for walking animation (just 2 frames for smooth animation)
        """
        if scale is None:
            scale = self.scale

        # Only use first 2 columns for walking animation to avoid jarring changes
        # Column 0: Idle/base pose
        # Column 1: Walking variation
        frames = []
        for col in range(min(2, self.sprite_sheet.columns)):
            sprite = self.sprite_sheet.get_sprite(col, character_row, scale)
            frames.append(sprite)

        # If we only got 1 frame, duplicate it for smooth animation
        if len(frames) == 1:
            frames.append(frames[0])

        return frames
