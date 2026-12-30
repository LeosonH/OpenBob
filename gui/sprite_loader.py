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

EYE_ROW, EYE_COLUMNS = 5, (6, 9)
EYE_COLOR = (44, 30, 36)
OUTLINE_COLOR = (50, 34, 40)
ACTIVE_OUTLINE_COLOR = (255, 208, 84)  # Golden, for the app you're using


def _mix_colors(a, b):
    """Get the color halfway between two colors."""
    return tuple((x + y) // 2 for x, y in zip(a, b))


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
            Dict of frame name -> sprite (see _create_frames)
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

            self._characters[app_name] = self._create_frames(layers)
        return self._characters[app_name]

    def _create_frames(self, layers):
        """Draw a character's animation frames from its layers.

        Args:
            layers: (column, row) of each piece, body first

        Returns:
            Dict of frame name -> outlined sprite, in screen pixels. "icon" is a
            smaller version for lists.
        """
        pieces = [self.sprite_sheet.get_sprite(col, row) for col, row in layers]
        body = pieces[0]
        skin, skin_shade = body.get_at((7, 4)), body.get_at((5, 1 if layers[0][1] < 3 else 3))

        def dress(eye_color):
            """Put the pieces together with the given eyes."""
            art = pygame.Surface((16, 16), pygame.SRCALPHA)
            art.blit(body, (0, 0))
            for x in EYE_COLUMNS:
                art.set_at((x, EYE_ROW), eye_color)
            for piece in pieces[1:]:
                art.blit(piece, (0, 0))
            return art

        def move(art, rect, dy):
            """Copy a figure with one part of it moved up or down."""
            result = art.copy()
            part = art.subsurface(rect).copy()
            result.fill((0, 0, 0, 0), rect)
            result.blit(part, (rect[0], rect[1] + dy))
            return result

        def breathe(art):
            """Lower the upper body by a pixel, keeping the feet in place."""
            result = art.copy()
            result.fill((0, 0, 0, 0), (0, 0, 16, 1))
            result.blit(art, (0, 1), (0, 0, 16, 12))
            return result

        awake, asleep = dress(EYE_COLOR), dress(_mix_colors(skin, skin_shade))
        poses = {
            'idle': awake,
            'idle_low': breathe(awake),
            'blink': asleep,
            'blink_low': breathe(asleep),
            # Opposite arm and leg lift together
            'walk_0': move(move(awake, (3, 13, 5, 3), -1), (13, 7, 3, 8), -1),
            'walk_1': move(move(awake, (8, 13, 5, 3), -1), (0, 7, 3, 8), -1),
            'lie': pygame.transform.rotate(asleep, 90),
        }
        for name in ('idle', 'idle_low', 'blink', 'blink_low'):  # Seated: feet out of view
            poses[f'sit_{name}'] = poses[name].subsurface((0, 0, 16, 14)).copy()

        frames = {}
        for name, art in poses.items():
            frames[name] = self._outline(art, OUTLINE_COLOR)
            frames[f'{name}_active'] = self._outline(art, ACTIVE_OUTLINE_COLOR)
        frames['icon'] = self._outline(awake, OUTLINE_COLOR, scale=2)
        return frames

    def _outline(self, art, color, scale=None):
        """Add a one-pixel outline so the figure stands out, then enlarge it."""
        w, h = art.get_size()
        silhouette = pygame.mask.from_surface(art, 0).to_surface(setcolor=color, unsetcolor=(0, 0, 0, 0))
        result = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
        for offset in ((0, 1), (2, 1), (1, 0), (1, 2)):
            result.blit(silhouette, offset)
        result.blit(art, (1, 1))
        scale = scale or self.scale
        return pygame.transform.scale(result, (int((w + 2) * scale), int((h + 2) * scale)))
