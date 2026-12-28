"""Pygame-based house view for window tracking."""
import math
import pygame
import random
import sys
import time
from typing import Dict, List, Optional
import logging

from core.data_models import WindowInfo
from core.personification import PersonificationManager, get_app_name
from gui.daylight import create_light_map, get_darkness
from gui.fonts import get_font, render_text
from gui.pygame_sprites import Persona, Door, SpeechBubble
from gui.pygame_particles import ParticleSystem
from gui.pygame_sounds import SoundManager
from config import ALWAYS_ON_TOP, DAY_NIGHT_CYCLE
from utils.formatters import format_timedelta, format_duration_words
from datetime import datetime, timedelta
import platform


class Button:
    """Base button class for UI elements."""

    def __init__(self, pos, size=40):
        """Initialize button.

        Args:
            pos: (x, y) position
            size: Button size
        """
        self.pos = pos
        self.size = size
        self.rect = pygame.Rect(pos[0] - size // 2, pos[1] - size // 2, size, size)
        self.hover = False

    def update(self, mouse_pos):
        """Update button state.

        Args:
            mouse_pos: Current mouse position (x, y)
        """
        self.hover = self.rect.collidepoint(mouse_pos)

    def handle_click(self, mouse_pos):
        """Check if button was clicked.

        Args:
            mouse_pos: Mouse click position (x, y)

        Returns:
            bool: True if button was clicked
        """
        return self.rect.collidepoint(mouse_pos)

    def _draw_background(self, screen):
        """Draw button background.

        Args:
            screen: Pygame surface to draw on
        """
        bg_color = (80, 80, 80) if self.hover else (100, 100, 100)
        pygame.draw.rect(screen, bg_color, self.rect, border_radius=8)
        pygame.draw.rect(screen, (60, 60, 60), self.rect, 2, border_radius=8)

    def _draw_label(self, screen, text, color=(120, 120, 120)):
        """Draw label below button.

        Args:
            screen: Pygame surface to draw on
            text: Label text
            color: Text color
        """
        label_surf = render_text(text, 18, color)
        label_rect = label_surf.get_rect(center=(self.rect.centerx, self.rect.bottom + 12))
        screen.blit(label_surf, label_rect)

    def draw(self, screen):
        """Draw the button. Override in subclasses.

        Args:
            screen: Pygame surface to draw on
        """
        raise NotImplementedError("Subclasses must implement draw()")


class MuteButton(Button):
    """Mute button UI element."""

    def __init__(self, pos, size=40):
        """Initialize mute button."""
        super().__init__(pos, size)
        self.is_muted = False

    def toggle(self):
        """Toggle mute state."""
        self.is_muted = not self.is_muted

    def draw(self, screen):
        """Draw the mute button."""
        self._draw_background(screen)

        # Label
        label_text = "Mute" if not self.is_muted else "Unmute"
        self._draw_label(screen, label_text)

        # Draw speaker icon
        center_x, center_y = self.rect.center
        icon_color = (240, 240, 240)

        if self.is_muted:
            # Speaker with X
            # Speaker cone
            pygame.draw.polygon(screen, icon_color, [
                (center_x - 8, center_y - 4),
                (center_x - 8, center_y + 4),
                (center_x - 14, center_y + 8),
                (center_x - 14, center_y - 8)
            ])
            # Speaker body
            pygame.draw.rect(screen, icon_color, (center_x - 14, center_y - 3, 4, 6))

            # X symbol
            pygame.draw.line(screen, (255, 60, 60), (center_x - 2, center_y - 6), (center_x + 6, center_y + 2), 3)
            pygame.draw.line(screen, (255, 60, 60), (center_x + 6, center_y - 6), (center_x - 2, center_y + 2), 3)
        else:
            # Speaker with sound waves
            # Speaker cone
            pygame.draw.polygon(screen, icon_color, [
                (center_x - 8, center_y - 4),
                (center_x - 8, center_y + 4),
                (center_x - 14, center_y + 8),
                (center_x - 14, center_y - 8)
            ])
            # Speaker body
            pygame.draw.rect(screen, icon_color, (center_x - 14, center_y - 3, 4, 6))

            # Sound waves as curved brackets - using arcs positioned to look like )
            # Small wave
            pygame.draw.arc(screen, icon_color, (center_x - 4, center_y - 5, 10, 10), -1.57, 1.57, 2)
            # Medium wave
            pygame.draw.arc(screen, icon_color, (center_x - 2, center_y - 8, 14, 16), -1.57, 1.57, 2)
            # Large wave
            pygame.draw.arc(screen, icon_color, (center_x, center_y - 11, 18, 22), -1.57, 1.57, 2)


class StatsButton(Button):
    """Stats button UI element."""

    def draw(self, screen):
        """Draw the stats button."""
        self._draw_background(screen)
        self._draw_label(screen, "Stats")

        # Draw bar chart icon
        center_x, center_y = self.rect.center
        icon_color = (240, 240, 240)

        # Three bars of different heights
        bar_width = 6
        bar_spacing = 3
        bar_heights = [8, 14, 11]

        for i, height in enumerate(bar_heights):
            x = center_x - (len(bar_heights) * (bar_width + bar_spacing)) // 2 + i * (bar_width + bar_spacing)
            y = center_y + 10 - height
            pygame.draw.rect(screen, icon_color, (x, y, bar_width, height))


class AlwaysOnTopButton(Button):
    """Always-on-top toggle button UI element."""

    def __init__(self, pos, size=40):
        """Initialize always-on-top button."""
        super().__init__(pos, size)
        self.is_pinned = ALWAYS_ON_TOP

    def toggle(self):
        """Toggle pinned state."""
        self.is_pinned = not self.is_pinned

    def draw(self, screen):
        """Draw the always-on-top button."""
        self._draw_background(screen)

        # Label (golden when pinned)
        label_color = (255, 215, 0) if self.is_pinned else (120, 120, 120)
        self._draw_label(screen, "Always On Top", label_color)

        # Draw pin icon
        center_x, center_y = self.rect.center
        icon_color = (255, 215, 0) if self.is_pinned else (240, 240, 240)

        if self.is_pinned:
            # Pinned icon (pushpin pushed in)
            # Pin head (circle)
            pygame.draw.circle(screen, icon_color, (center_x, center_y - 6), 5)
            pygame.draw.circle(screen, (200, 180, 0), (center_x, center_y - 6), 5, 2)
            # Pin body (rectangle)
            pygame.draw.rect(screen, icon_color, (center_x - 2, center_y - 1, 4, 10))
            # Pin point
            pygame.draw.polygon(screen, icon_color, [
                (center_x - 2, center_y + 9),
                (center_x + 2, center_y + 9),
                (center_x, center_y + 13)
            ])
        else:
            # Unpinned icon (pushpin at angle)
            # Pin head (circle)
            pygame.draw.circle(screen, icon_color, (center_x - 3, center_y - 4), 5)
            pygame.draw.circle(screen, (180, 180, 180), (center_x - 3, center_y - 4), 5, 2)
            # Pin body (rotated rectangle)
            points = [
                (center_x - 1, center_y + 1),
                (center_x + 1, center_y - 1),
                (center_x + 7, center_y + 5),
                (center_x + 5, center_y + 7)
            ]
            pygame.draw.polygon(screen, icon_color, points)
            # Pin point
            pygame.draw.polygon(screen, icon_color, [
                (center_x + 5, center_y + 7),
                (center_x + 7, center_y + 5),
                (center_x + 10, center_y + 10)
            ])


logger = logging.getLogger(__name__)


def set_window_always_on_top(enable=True):
    """Set the pygame window to always stay on top (platform-specific).

    Args:
        enable: True to enable always-on-top, False to disable
    """
    system = platform.system()

    try:
        if system == "Windows":
            # Windows implementation
            import win32gui
            import win32con

            # Get pygame window handle
            hwnd = pygame.display.get_wm_info()['window']

            # Set window as topmost or not topmost
            flag = win32con.HWND_TOPMOST if enable else win32con.HWND_NOTOPMOST
            win32gui.SetWindowPos(
                hwnd,
                flag,
                0, 0, 0, 0,
                win32con.SWP_NOMOVE | win32con.SWP_NOSIZE
            )
            logger.info(f"Window always-on-top {'enabled' if enable else 'disabled'} (Windows)")

        elif system == "Darwin":  # macOS
            # macOS implementation
            from Cocoa import NSApp, NSFloatingWindowLevel, NSNormalWindowLevel

            # Get the pygame window
            window = NSApp.windows()[0]
            level = NSFloatingWindowLevel if enable else NSNormalWindowLevel
            window.setLevel_(level)
            logger.info(f"Window always-on-top {'enabled' if enable else 'disabled'} (macOS)")

        else:
            logger.warning(f"Always-on-top not supported on platform: {system}")

    except Exception as e:
        logger.warning(f"Failed to set window always on top: {e}")


# Constants
SCREEN_WIDTH = 900
SCREEN_HEIGHT = 600
FPS = 60
BACKGROUND_COLOR = (245, 235, 220)

# House area
HOUSE_RECT = pygame.Rect(50, 50, 800, 450)

# Door position
DOOR_POS = (50, 250)
DOOR_CENTER_OFFSET = (20, 40)

# Speech text options
ENTRY_TEXT_OPTIONS = [
    "Hello everyone!", "I'm here!", "Just arrived!", "Hey there!",
    "What's up?", "Good to be here!", "Hi folks!", "Made it!",
    "Knock knock!", "Coming through!", "Room for one more?",
    "Hope I'm not late!", "I'm back!", "Mind if I join?",
    "Thanks for having me!", "Finally here!", "Let me in!",
    "Honey, I'm home!", "Anybody home?", "Guess who's here!",
    "Did I miss anything?", "Perfect timing!", "Ready when you are!",
    "At your service!", "Couldn't stay away!", "What did I miss?"
]

EXIT_TEXT_OPTIONS = [
    "Goodbye!", "See you later!", "Gotta go!", "Catch you later!",
    "Time to leave!", "Bye everyone!", "Heading out!", "Later!",
    "Peace out!", "Take care!"
]

ACTIVE_TEXT_OPTIONS = [
    "I'm focused right now!", "Check this out!", "Working on something cool",
    "This is interesting...", "Let me show you this", "Almost done here!",
    "Getting things done", "In the zone!", "Making progress", "Hold on a sec...",
    "This is awesome!", "Just a moment...", "Concentrating hard",
    "Got something here", "Pay attention to me!"
]

IDLE_TEXT_OPTIONS = [
    "Just hanging out", "Taking a break", "Hmm...", "Waiting around",
    "Doing my thing", "Chilling here", "La la la...", "What's everyone up to?",
    "Relaxing for a bit", "Just vibing", "Minding my own business", "Anyone there?",
    "Feeling good", "Taking it easy", "Yawn...", "Stretching my legs",
    "Nice day in here", "What should I do next?", "Enjoying the moment",
    "All good over here"
]

# Furniture spots personas can use (positions are where a persona stands)
DESK_SPOTS = [(750, 215), (705, 215), (795, 215)]  # In front of the monitor
SOFA_SPOTS = [(305, 150), (365, 150)]               # Sofa cushions

# Behaviour thresholds (seconds since an app last had focus)
SOFA_AFTER_SECONDS = 3 * 60     # Idle apps go and sit on the sofa
NAP_AFTER_SECONDS = 15 * 60     # Long-idle apps doze off
RETURN_GREETING_AFTER_SECONDS = 10 * 60  # "You're back!" when refocused after this long
BEHAVIOR_UPDATE_INTERVAL = 0.5  # How often to re-check where personas should be

# Chance an idle persona says something about its own usage instead of a stock line
CONTEXT_SPEECH_CHANCE = 0.6

# "Switch to" timing (seconds)
SWITCH_RETRY_AFTER = 0.7   # Try the stronger method if the app isn't in front by now
SWITCH_GIVE_UP_AFTER = 2.5  # Then tell the user it didn't work

# Persona details card (opened by clicking a persona)
CARD_WIDTH = 260
CARD_HEIGHT = 196
CARD_BORDER_COLOR = (100, 140, 180)
CARD_TITLE_COLOR = (40, 60, 80)
CARD_LABEL_COLOR = (120, 130, 140)
CARD_VALUE_COLOR = (40, 50, 60)
CARD_BUTTON_COLOR = (70, 120, 180)
CARD_BUTTON_HOVER_COLOR = (50, 100, 165)
STATE_DESCRIPTIONS = {
    'desk': ("At the desk", (220, 170, 30)),
    'sofa': ("Resting on the sofa", (156, 40, 40)),
    'nap': ("Napping", (90, 110, 170)),
    'roam': ("Wandering around", (80, 150, 90)),
}

# Spawn margins
SPAWN_MARGIN_X = 100
SPAWN_MARGIN_TOP = 120
SPAWN_MARGIN_BOTTOM = 80

# Proximity thresholds
DOOR_PROXIMITY_THRESHOLD = 50

# Display settings
FPS_FONT_SIZE = 24
FPS_DISPLAY_POS = (10, 10)
FPS_TEXT_COLOR = (100, 100, 100)

# Mute button settings
MUTE_BUTTON_SIZE = 40
MUTE_BUTTON_POS = (SCREEN_WIDTH - 60, SCREEN_HEIGHT - 60)

# Stats button settings
STATS_BUTTON_SIZE = 40
STATS_BUTTON_POS = (60, SCREEN_HEIGHT - 60)

# Stats panel periods: (label, days of saved totals, or None for this session)
STATS_PERIODS = [("Today", 1), ("Last 7 days", 7), ("This session", None)]
STATS_MAX_ROWS = 8

# Area the day/night light falls on (the house and its wallpaper)
LIT_RECT = pygame.Rect(HOUSE_RECT.x - 10, HOUSE_RECT.y - 40, HOUSE_RECT.width + 20, HOUSE_RECT.height + 50)
LAMP_POS = (792, 182)
MONITOR_POS = (750, 170)
LIGHT_UPDATE_INTERVAL = 10.0  # Seconds between checks of the time of day

# Always on top button settings
ALWAYS_ON_TOP_BUTTON_SIZE = 40
ALWAYS_ON_TOP_BUTTON_POS = (SCREEN_WIDTH // 2, SCREEN_HEIGHT - 60)


class PygameHouseView:
    """Pygame-based house visualization."""

    def __init__(self, tracker, personification_manager: PersonificationManager):
        """Initialize pygame house view.

        Args:
            tracker: TimeTracker instance
            personification_manager: PersonificationManager instance
        """
        # Initialize pygame
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("OpenBob - Watch Your Apps Live!")
        self.clock = pygame.time.Clock()

        # Initialize sprite system
        from pathlib import Path
        sprite_sheet_path = Path(__file__).parent.parent / 'assets' / 'Spritesheet' / 'roguelikeChar_transparent.png'
        if sprite_sheet_path.exists():
            Persona.initialize_sprites(str(sprite_sheet_path))
            logging.info("Character sprites loaded successfully")
        else:
            logging.warning(f"Sprite sheet not found at {sprite_sheet_path}, using emoji fallback")

        # Set always on top if enabled in config
        if ALWAYS_ON_TOP:
            set_window_always_on_top(True)

        self.tracker = tracker
        self.personification_manager = personification_manager

        # Sprite groups
        self.all_sprites = pygame.sprite.Group()
        self.personas = pygame.sprite.Group()
        self.speech_bubbles = pygame.sprite.Group()

        # Door
        self.door = Door(DOOR_POS)
        self.all_sprites.add(self.door)

        # Tracking
        self._persona_map: Dict[int, Persona] = {}  # hwnd -> Persona
        self._exiting_personas = set()
        self._initial_load = True
        self._initial_windows_queue = []  # Queue for staggered initial entry
        self._last_spawn_time = 0.0  # Track when last persona was spawned
        self._spawn_delay = 0.5  # Delay between spawning personas (seconds)

        # Idle wandering
        self._last_wander_time: Dict[int, float] = {}  # hwnd -> last wander time
        self._wander_interval_min = 12.0  # Minimum seconds between wanders
        self._wander_interval_max = 40.0  # Maximum seconds between wanders

        # Idle speech
        self._last_speech_time: Dict[int, float] = {}  # hwnd -> last idle speech time
        self._speech_interval_min = 30.0  # Minimum seconds between idle speech (was 15.0)
        self._speech_interval_max = 90.0  # Maximum seconds between idle speech (was 45.0)
        self._speech_display_time: Dict[int, float] = {}  # hwnd -> when speech was displayed
        self._speech_duration = 5.0  # How long to display speech bubbles (seconds)

        # Persona spawn tracking
        self._persona_spawn_time: Dict[int, float] = {}  # hwnd -> spawn time
        self._speech_grace_period = 3.0  # Seconds before persona can speak after spawning

        # Behaviour: where each persona is (roam, desk, sofa, nap) and who holds which spot
        self._window_info: Dict[int, WindowInfo] = {}  # hwnd -> latest window data
        self._persona_state: Dict[int, str] = {}  # hwnd -> behaviour state
        self._spot_owner: Dict[tuple, int] = {}  # spot -> hwnd
        self._last_behavior_update = 0.0

        # Persona details card
        self._selected_hwnd: Optional[int] = None
        self._card_rect: Optional[pygame.Rect] = None
        self._card_button_rect: Optional[pygame.Rect] = None
        self._card_message = None  # (text, shown_at) after a failed switch
        self._pending_switch = None  # Switch request waiting to be confirmed
        self._hand_cursor = False

        # Speech based on usage
        self._active_speech = set()  # hwnds currently showing their "active" line
        self._idle_before_active: Dict[int, float] = {}  # hwnd -> idle seconds before refocus

        # House and furniture (static, drawn once)
        self._background_surface = self._create_background()

        # Day and night
        self._darkness = 0.0
        self._light_map = None
        self._last_light_update = 0.0

        # Particle system
        self.particles = ParticleSystem()

        # Sound system
        self.sounds = SoundManager(enabled=True)
        self.sounds.play_ambient(volume=0.05)

        # Door sound tracking
        self._door_was_open = False

        # Mute button
        self.mute_button = MuteButton(MUTE_BUTTON_POS, MUTE_BUTTON_SIZE)

        # Stats button and overlay
        self.stats_button = StatsButton(STATS_BUTTON_POS, STATS_BUTTON_SIZE)
        self.show_stats = False
        self._stats_period = 0 if getattr(tracker, 'stats', None) else len(STATS_PERIODS) - 1
        self._stats_tab_rects = []

        # Always on top button
        self.always_on_top_button = AlwaysOnTopButton(ALWAYS_ON_TOP_BUTTON_POS, ALWAYS_ON_TOP_BUTTON_SIZE)

        logger.info("Pygame house view initialized")

    def _draw_rug(self, surface, x, y, rug_x, rug_y):
        """Draw floor rug with pattern and fringe."""
        RUG_RED = (140, 50, 50)
        RUG_PATTERN = (180, 80, 80)
        WOOD_DARK = (101, 67, 33)

        # Main rug body
        pygame.draw.rect(surface, RUG_RED, (rug_x, rug_y, 200, 140))
        pygame.draw.rect(surface, WOOD_DARK, (rug_x, rug_y, 200, 140), 3)

        # Rug pattern (pixel art diamonds)
        for i in range(4):
            for j in range(3):
                px, py = rug_x + 30 + i * 45, rug_y + 20 + j * 40
                pygame.draw.polygon(surface, RUG_PATTERN, [
                    (px, py - 6), (px + 6, py), (px, py + 6), (px - 6, py)
                ])

        # Rug fringe (tassels)
        for i in range(0, 200, 8):
            pygame.draw.rect(surface, WOOD_DARK, (rug_x + i, rug_y + 140, 4, 6))
            pygame.draw.rect(surface, WOOD_DARK, (rug_x + i, rug_y - 6, 4, 6))

    def _draw_sofa(self, surface, sofa_x, sofa_y):
        """Draw pixel art sofa with cushions."""
        FABRIC_RED = (156, 40, 40)
        FABRIC_RED_DARK = (112, 28, 28)
        WOOD_DARK = (101, 67, 33)
        WOOD_MID = (139, 90, 43)

        # Sofa base
        pygame.draw.rect(surface, FABRIC_RED_DARK, (sofa_x, sofa_y + 15, 90, 35))
        pygame.draw.rect(surface, FABRIC_RED, (sofa_x + 2, sofa_y + 17, 86, 31))

        # Back cushion
        pygame.draw.rect(surface, FABRIC_RED_DARK, (sofa_x, sofa_y, 90, 20))
        pygame.draw.rect(surface, FABRIC_RED, (sofa_x + 2, sofa_y + 2, 86, 16))

        # Seat cushions
        for i in range(3):
            cx = sofa_x + 8 + i * 26
            pygame.draw.rect(surface, FABRIC_RED, (cx, sofa_y + 20, 22, 20))
            pygame.draw.rect(surface, FABRIC_RED_DARK, (cx, sofa_y + 20, 22, 20), 1)
            pygame.draw.line(surface, FABRIC_RED_DARK, (cx + 11, sofa_y + 22), (cx + 11, sofa_y + 38), 1)

        # Armrests
        pygame.draw.rect(surface, FABRIC_RED_DARK, (sofa_x - 2, sofa_y + 10, 8, 30))
        pygame.draw.rect(surface, FABRIC_RED_DARK, (sofa_x + 84, sofa_y + 10, 8, 30))

        # Wooden legs
        for lx in [sofa_x + 5, sofa_x + 35, sofa_x + 65, sofa_x + 80]:
            pygame.draw.rect(surface, WOOD_DARK, (lx, sofa_y + 50, 6, 8))

    def _draw_desk_and_monitor(self, surface, desk_x, desk_y):
        """Draw desk with monitor and lamp."""
        WOOD_DARK = (101, 67, 33)
        WOOD_MID = (139, 90, 43)
        WOOD_LIGHT = (180, 122, 48)
        SCREEN_BLUE = (48, 84, 150)
        SCREEN_CYAN = (88, 140, 190)
        METAL_GRAY = (120, 120, 130)
        METAL_LIGHT = (160, 160, 170)

        # Desk surface
        pygame.draw.rect(surface, WOOD_DARK, (desk_x, desk_y + 35, 120, 8))
        pygame.draw.rect(surface, WOOD_MID, (desk_x + 2, desk_y + 37, 116, 4))

        # Desk front panel with wood grain
        pygame.draw.rect(surface, WOOD_MID, (desk_x + 5, desk_y + 43, 110, 25))
        pygame.draw.rect(surface, WOOD_DARK, (desk_x + 5, desk_y + 43, 110, 25), 1)
        for i in range(desk_y + 45, desk_y + 66, 4):
            pygame.draw.line(surface, WOOD_LIGHT, (desk_x + 8, i), (desk_x + 112, i), 1)

        # Desk legs
        pygame.draw.rect(surface, WOOD_DARK, (desk_x + 10, desk_y + 43, 8, 25))
        pygame.draw.rect(surface, WOOD_DARK, (desk_x + 102, desk_y + 43, 8, 25))

        # Monitor
        monitor_x, monitor_y = desk_x + 35, desk_y
        pygame.draw.rect(surface, METAL_GRAY, (monitor_x + 18, monitor_y + 38, 14, 5))
        pygame.draw.rect(surface, METAL_GRAY, (monitor_x + 22, monitor_y + 30, 6, 8))
        pygame.draw.rect(surface, (20, 20, 22), (monitor_x, monitor_y + 2, 50, 35))
        pygame.draw.rect(surface, METAL_LIGHT, (monitor_x, monitor_y + 2, 50, 2))
        pygame.draw.rect(surface, SCREEN_BLUE, (monitor_x + 4, monitor_y + 6, 42, 26))
        pygame.draw.rect(surface, SCREEN_CYAN, (monitor_x + 6, monitor_y + 8, 38, 3))
        pygame.draw.rect(surface, SCREEN_CYAN, (monitor_x + 8, monitor_y + 14, 15, 2))
        pygame.draw.rect(surface, SCREEN_CYAN, (monitor_x + 8, monitor_y + 18, 22, 2))
        pygame.draw.rect(surface, SCREEN_CYAN, (monitor_x + 8, monitor_y + 22, 18, 2))

        # Desk lamp
        lamp_x, lamp_y = desk_x + 95, desk_y + 25
        pygame.draw.rect(surface, METAL_GRAY, (lamp_x + 6, lamp_y + 10, 3, 12))
        pygame.draw.circle(surface, METAL_GRAY, (lamp_x + 7, lamp_y + 8), 4)
        pygame.draw.polygon(surface, (255, 240, 200), [
            (lamp_x, lamp_y), (lamp_x + 14, lamp_y), (lamp_x + 12, lamp_y + 8), (lamp_x + 2, lamp_y + 8)
        ])
        pygame.draw.polygon(surface, METAL_GRAY, [
            (lamp_x, lamp_y), (lamp_x + 14, lamp_y), (lamp_x + 12, lamp_y + 8), (lamp_x + 2, lamp_y + 8)
        ], 1)
        pygame.draw.ellipse(surface, METAL_GRAY, (lamp_x + 3, lamp_y + 22, 8, 3))

    def _draw_tables_and_shelves(self, surface, x, y, w, h):
        """Draw coffee table, bookshelf, and side table."""
        WOOD_DARK = (101, 67, 33)
        WOOD_MID = (139, 90, 43)
        WOOD_LIGHT = (180, 122, 48)
        SHELF_BEIGE = (200, 180, 140)

        # Bookshelf
        shelf_x, shelf_y = x + 30, y + h - 120
        pygame.draw.rect(surface, WOOD_DARK, (shelf_x, shelf_y, 60, 100))
        pygame.draw.rect(surface, WOOD_MID, (shelf_x + 2, shelf_y + 2, 56, 96))
        for i in range(4):
            sy = shelf_y + 5 + i * 24
            pygame.draw.rect(surface, SHELF_BEIGE, (shelf_x + 4, sy, 52, 3))
            pygame.draw.rect(surface, WOOD_DARK, (shelf_x + 4, sy, 52, 1))

        # Books
        book_colors = [(180, 60, 60), (60, 120, 180), (60, 150, 80),
                      (200, 150, 50), (140, 80, 160), (220, 100, 50)]
        random.seed(42)
        for shelf_idx in range(4):
            sy = shelf_y + 8 + shelf_idx * 24
            bx = shelf_x + 6
            while bx < shelf_x + 50:
                book_color = random.choice(book_colors)
                book_width = random.randint(4, 9)
                book_height = random.randint(16, 20)
                pygame.draw.rect(surface, book_color, (bx, sy, book_width, book_height))
                pygame.draw.rect(surface, tuple(min(c + 40, 255) for c in book_color),
                               (bx + 1, sy + 1, book_width - 2, 2))
                pygame.draw.rect(surface, tuple(max(c - 40, 0) for c in book_color),
                               (bx, sy, book_width, book_height), 1)
                bx += book_width + random.randint(0, 2)
        random.seed()

    def _draw_plants(self, surface, x, y, w, h):
        """Draw pixel art plants in pots."""
        PLANT_GREEN_DARK = (28, 100, 28)
        PLANT_GREEN_LIGHT = (48, 156, 48)

        plant_positions = [
            (x + 200, y + 70),  # Top middle
        ]

        for px, py in plant_positions:
            # Pot
            pygame.draw.polygon(surface, (140, 70, 40), [
                (px + 6, py + 20), (px + 19, py + 20), (px + 17, py + 30), (px + 8, py + 30)
            ])
            pygame.draw.rect(surface, (100, 50, 30), (px + 6, py + 20, 13, 10), 1)
            pygame.draw.rect(surface, (80, 50, 30), (px + 7, py + 20, 11, 3))

            # Leaves
            leaf_positions = [
                (px + 12, py + 8), (px + 8, py + 12), (px + 16, py + 12),
                (px + 10, py + 16), (px + 14, py + 16), (px + 12, py + 18)
            ]
            for lx, ly in leaf_positions:
                pygame.draw.ellipse(surface, PLANT_GREEN_DARK, (lx - 3, ly - 4, 8, 10))
                pygame.draw.ellipse(surface, PLANT_GREEN_LIGHT, (lx - 2, ly - 3, 6, 8))
                pygame.draw.line(surface, PLANT_GREEN_DARK, (lx, ly - 2), (lx, ly + 3), 1)

    def _create_furniture(self):
        """Create static furniture layer with pixel art style.

        Returns:
            Surface with furniture drawn
        """
        surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)

        x, y = HOUSE_RECT.x, HOUSE_RECT.y
        w, h = HOUSE_RECT.width, HOUSE_RECT.height

        # Draw furniture using helper methods
        rug_x, rug_y = x + w // 2 - 100, y + h // 2 - 20
        self._draw_rug(surface, x, y, rug_x, rug_y)

        sofa_x, sofa_y = x + 240, y + 70
        self._draw_sofa(surface, sofa_x, sofa_y)

        desk_x, desk_y = x + w - 160, y + 100
        self._draw_desk_and_monitor(surface, desk_x, desk_y)

        self._draw_tables_and_shelves(surface, x, y, w, h)
        self._draw_plants(surface, x, y, w, h)

        return surface

    def _create_background(self):
        """Draw everything that never moves (floor, walls, furniture) once.

        Returns:
            Surface to copy to the screen each frame
        """
        # No alpha channel: on macOS the window surface has one, and copying a
        # background with alpha 0 into it breaks transparency for everything
        # drawn on top.
        surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), 0, 32, (0xFF0000, 0xFF00, 0xFF, 0))
        surface.fill(BACKGROUND_COLOR)
        self._draw_house(surface)
        surface.blit(self._create_furniture(), (0, 0))
        return surface

    def _draw_house(self, surface):
        """Draw the house background with pixel art style.

        Args:
            surface: Surface to draw on
        """
        # Pixel art color palette for floor
        FLOOR_BASE = (210, 180, 140)
        FLOOR_LIGHT = (230, 200, 160)
        FLOOR_DARK = (180, 150, 110)
        PLANK_LINE = (160, 130, 90)
        WALL_BASE = (200, 190, 170)
        WALL_SHADE = (180, 170, 150)
        SHADOW = (80, 80, 80)

        # Drop shadow
        shadow_rect = HOUSE_RECT.copy()
        shadow_rect.x += 5
        shadow_rect.y += 5
        pygame.draw.rect(surface, SHADOW, shadow_rect)

        # Wall background (subtle wallpaper effect)
        wall_rect = pygame.Rect(HOUSE_RECT.x - 10, HOUSE_RECT.y - 40,
                                HOUSE_RECT.width + 20, HOUSE_RECT.height + 50)
        pygame.draw.rect(surface, WALL_BASE, wall_rect)
        # Wallpaper pattern (small dots)
        for wx in range(wall_rect.x + 10, wall_rect.right - 10, 20):
            for wy in range(wall_rect.y + 10, wall_rect.bottom - 10, 20):
                pygame.draw.circle(surface, WALL_SHADE, (wx, wy), 2)

        # Main floor base
        pygame.draw.rect(surface, FLOOR_BASE, HOUSE_RECT)

        # Pixel art wood planks with detail
        plank_height = 40
        plank_y = HOUSE_RECT.y
        plank_offset = 0

        while plank_y < HOUSE_RECT.bottom:
            current_height = min(plank_height, HOUSE_RECT.bottom - plank_y)

            # Alternate plank offset for realistic wood floor pattern
            x_start = HOUSE_RECT.x

            while x_start < HOUSE_RECT.right:
                # Randomize plank width for variety (but keep consistent with seed)
                random.seed(int(plank_y) + int(x_start))
                plank_width = random.randint(80, 140)
                plank_width = min(plank_width, HOUSE_RECT.right - x_start)

                # Plank color variation (some lighter, some darker)
                color_var = random.choice([FLOOR_BASE, FLOOR_LIGHT, FLOOR_DARK])

                # Draw plank
                plank_rect = pygame.Rect(x_start, plank_y, plank_width, current_height)
                pygame.draw.rect(surface, color_var, plank_rect)

                # Wood grain lines (2-4 per plank)
                num_grains = random.randint(2, 4)
                for _ in range(num_grains):
                    grain_y = plank_y + random.randint(5, current_height - 5)
                    grain_length = random.randint(plank_width // 3, plank_width - 10)
                    grain_x = x_start + random.randint(5, max(5, plank_width - grain_length - 5))
                    pygame.draw.line(surface, PLANK_LINE,
                                   (grain_x, grain_y),
                                   (grain_x + grain_length, grain_y), 1)

                # Plank border (darker outline)
                pygame.draw.rect(surface, PLANK_LINE, plank_rect, 1)

                x_start += plank_width

            plank_y += current_height

        random.seed()  # Reset random seed

        # Outer border (house walls)
        pygame.draw.rect(surface, (40, 35, 30), HOUSE_RECT, 5)

        # Inner border highlight (pixel art depth)
        inner_border = HOUSE_RECT.copy()
        inner_border.inflate_ip(-10, -10)
        pygame.draw.line(surface, FLOOR_LIGHT,
                        (inner_border.left, inner_border.top),
                        (inner_border.right, inner_border.top), 2)
        pygame.draw.line(surface, FLOOR_LIGHT,
                        (inner_border.left, inner_border.top),
                        (inner_border.left, inner_border.bottom), 2)

        # Baseboard (trim along bottom)
        baseboard_rect = pygame.Rect(HOUSE_RECT.x, HOUSE_RECT.bottom - 15,
                                     HOUSE_RECT.width, 15)
        pygame.draw.rect(surface, (100, 80, 60), baseboard_rect)
        pygame.draw.rect(surface, (120, 100, 80),
                        (baseboard_rect.x + 2, baseboard_rect.y + 2,
                         baseboard_rect.width - 4, 8))
        pygame.draw.line(surface, (80, 60, 40),
                        (baseboard_rect.x, baseboard_rect.y),
                        (baseboard_rect.right, baseboard_rect.y), 2)

    def _get_door_center(self):
        """Get center position of door.

        Returns:
            Tuple (x, y)
        """
        return (DOOR_POS[0] + DOOR_CENTER_OFFSET[0], DOOR_POS[1] + DOOR_CENTER_OFFSET[1])

    def _get_random_position(self, for_persona=None):
        """Get a random position inside the house, away from other personas.

        Tries a few spots and keeps the one farthest from where the others
        are standing or heading, so personas don't pile up.

        Args:
            for_persona: Persona that is moving (ignored when measuring distance)

        Returns:
            Tuple (x, y)
        """
        others = [p.target_pos for p in self.personas if p is not for_persona]
        best, best_dist = None, -1.0
        for _ in range(8):
            x = random.randint(HOUSE_RECT.x + SPAWN_MARGIN_X, HOUSE_RECT.right - SPAWN_MARGIN_X)
            y = random.randint(HOUSE_RECT.y + SPAWN_MARGIN_TOP, HOUSE_RECT.bottom - SPAWN_MARGIN_BOTTOM)
            spots = others + list(DESK_SPOTS) + list(SOFA_SPOTS)
            dist = min(((x - ox) ** 2 + (y - oy) ** 2 for ox, oy in spots), default=float('inf'))
            if dist > best_dist:
                best, best_dist = (x, y), dist
        return best

    def _get_entry_text(self):
        """Get random entry text."""
        return random.choice(ENTRY_TEXT_OPTIONS)

    def _get_exit_text(self):
        """Get random exit text."""
        return random.choice(EXIT_TEXT_OPTIONS)

    def _get_active_text(self, hwnd=None):
        """Get the line a persona says when its app gets focus.

        Greets you if the app was ignored for a while, sometimes mentions
        how long you've focused on it, otherwise picks a stock line.
        """
        window = self._window_info.get(hwnd)
        idle_before = self._idle_before_active.get(hwnd, 0.0)
        if window and idle_before >= RETURN_GREETING_AFTER_SECONDS:
            gap = format_duration_words(idle_before)
            return random.choice([
                f"You're back! It's been {gap}.",
                f"Missed me? It's been {gap}!",
                f"{gap} without me? Rude!",
            ])
        if window and window.active_time.total_seconds() >= 30 * 60 and random.random() < 0.5:
            focus = format_duration_words(window.active_time.total_seconds())
            return random.choice([
                f"{focus} of focus so far!",
                f"We've worked together for {focus}!",
            ])
        return random.choice(ACTIVE_TEXT_OPTIONS)

    def _get_idle_text(self, hwnd=None):
        """Get idle speech for a non-active persona, often about its own usage."""
        context = self._get_context_lines(hwnd)
        if context and random.random() < CONTEXT_SPEECH_CHANCE:
            return random.choice(context)
        return random.choice(IDLE_TEXT_OPTIONS)

    def _get_context_lines(self, hwnd):
        """Build idle lines from real usage data and the time of day.

        Args:
            hwnd: Window handle of the persona

        Returns:
            List of candidate lines (may be empty)
        """
        window = self._window_info.get(hwnd)
        if not window:
            return []

        lines = []
        idle = window.idle_seconds
        if idle >= 10 * 60:
            gap = format_duration_words(idle)
            lines += [f"Nobody's clicked me in {gap}...", f"Haven't seen you in {gap}!"]

        open_for = window.total_open_time.total_seconds()
        if open_for >= 30 * 60:
            lines.append(f"I've been open for {format_duration_words(open_for)}!")

        focus = window.active_time.total_seconds()
        if focus >= 15 * 60:
            lines.append(f"You've spent {format_duration_words(focus)} with me so far!")

        if window.window_count > 1:
            lines.append(f"I've got {window.window_count} windows open!")

        if self._persona_state.get(hwnd) == 'sofa':
            lines += ["This sofa is comfy...", "Might just stay here a while"]

        hour = datetime.now().hour
        if hour >= 23 or hour < 5:
            lines.append("Shouldn't we be asleep?")
        elif 5 <= hour < 9:
            lines.append("Morning! Coffee first?")
        elif 12 <= hour < 13:
            lines.append("Lunch break soon?")
        elif 17 <= hour < 18:
            lines.append("Almost quitting time?")

        return lines

    def update(self, windows: List[WindowInfo]):
        """Update view with current windows.

        Args:
            windows: List of WindowInfo objects
        """
        current_hwnds = {w.hwnd for w in windows if w.is_visible}
        self._window_info = {w.hwnd: w for w in windows if w.is_visible}

        # On initial load, queue all windows for staggered entry
        if self._initial_load and len(windows) > 0:
            self._initial_windows_queue = [w for w in windows if w.is_visible]
            self._initial_load = False
            self._last_spawn_time = time.time()
            return

        # If still processing initial queue, only update existing personas
        if self._initial_windows_queue:
            # Only update personas that already exist
            for window in windows:
                if window.is_visible and window.hwnd in self._persona_map:
                    self._update_persona(window)
            return

        # Normal operation: Remove personas for closed windows
        for hwnd in list(self._persona_map.keys()):
            if hwnd not in current_hwnds and hwnd not in self._exiting_personas:
                self._exit_persona(hwnd)

        # Add or update personas
        for window in windows:
            if not window.is_visible:
                continue

            if window.hwnd not in self._persona_map:
                self._add_persona(window)
            else:
                self._update_persona(window)

    def _process_initial_queue(self):
        """Process the initial windows queue, spawning personas gradually."""
        if not self._initial_windows_queue:
            return

        current_time = time.time()
        time_since_last_spawn = current_time - self._last_spawn_time

        # Check if enough time has passed to spawn next persona
        if time_since_last_spawn >= self._spawn_delay:
            # Get next window from queue
            window = self._initial_windows_queue.pop(0)

            # Add persona (will be silent since not during initial_load)
            if window.hwnd not in self._persona_map:
                self._add_persona(window, suppress_effects=True)

            self._last_spawn_time = current_time

    def _add_persona(self, window: WindowInfo, suppress_effects=False):
        """Add a new persona.

        Args:
            window: WindowInfo object
            suppress_effects: Whether to suppress entry effects (sparkles, sounds, speech)
        """
        # Get persona info
        persona_name, activity = self.personification_manager.get_persona_for_window(
            window.hwnd, window.title, window.process_name
        )

        # Extract emoji
        emoji = activity.split()[0] if activity else "🧑"

        # Entry speech (suppressed if requested or initial load)
        speech = None if suppress_effects else self._get_entry_text()

        # Create persona at door
        door_center = self._get_door_center()
        persona = Persona(emoji, persona_name, door_center, speech,
                          app_name=get_app_name(window.process_name))
        persona.window_count = window.window_count

        # Add to groups
        self.personas.add(persona)
        self.all_sprites.add(persona)
        if persona.speech_bubble:
            self.speech_bubbles.add(persona.speech_bubble)
            self.all_sprites.add(persona.speech_bubble)

        # Set target position
        target = self._get_random_position(for_persona=persona)
        persona.set_target(target)

        # Store mapping
        self._persona_map[window.hwnd] = persona

        # Track spawn time for grace period
        self._persona_spawn_time[window.hwnd] = time.time()

        # Initialize wander timer with highly varied random offset so personas don't all wander simultaneously
        # Use full range and add extra randomness to prevent clustering
        random_offset = random.uniform(self._wander_interval_min, self._wander_interval_max * 1.2)
        self._last_wander_time[window.hwnd] = time.time() - random_offset

        # Initialize idle speech timer with highly varied random offset
        # Use full range and add extra randomness to prevent clustering
        speech_offset = random.uniform(self._speech_interval_min, self._speech_interval_max * 1.2)
        self._last_speech_time[window.hwnd] = time.time() - speech_offset

        # Emit entry sparkles and sound (unless suppressed)
        if not suppress_effects:
            self.particles.emit_sparkles(door_center, count=25)
            self.sounds.play('hello', volume=0.4)

        logger.info(f"Added persona: {persona_name}")

    def _update_persona(self, window: WindowInfo):
        """Update existing persona.

        Args:
            window: WindowInfo object
        """
        if window.hwnd not in self._persona_map:
            return

        persona = self._persona_map[window.hwnd]

        # Update active state, window count and speech
        persona.is_active = window.is_active
        persona.window_count = window.window_count

        # Check if persona is still in grace period (just spawned)
        spawn_time = self._persona_spawn_time.get(window.hwnd, 0)
        in_grace_period = (time.time() - spawn_time) < self._speech_grace_period

        # Remember how long the app sat idle, for the "you're back" greeting
        if not window.is_active:
            self._idle_before_active[window.hwnd] = window.idle_seconds

        if window.is_active and not in_grace_period:
            # Say the active line once per focus
            if window.hwnd not in self._active_speech:
                speech = self._get_active_text(window.hwnd)
                persona.set_speech(speech)
                if persona.speech_bubble:
                    # pygame.sprite.Group.add() is idempotent - safe to call multiple times
                    self.speech_bubbles.add(persona.speech_bubble)
                    self.all_sprites.add(persona.speech_bubble)
                self._active_speech.add(window.hwnd)
                self._speech_display_time.pop(window.hwnd, None)
                self._idle_before_active[window.hwnd] = 0.0
        elif not window.is_active and window.hwnd in self._active_speech:
            # Clear the active line when the app loses focus (idle and exit speech are kept)
            self._active_speech.discard(window.hwnd)
            persona.set_speech(None)

    def _exit_persona(self, hwnd: int):
        """Start exit animation for persona.

        Args:
            hwnd: Window handle
        """
        if hwnd not in self._persona_map or hwnd in self._exiting_personas:
            return

        self._exiting_personas.add(hwnd)
        persona = self._persona_map[hwnd]
        self._release_spot(hwnd)
        self._persona_state.pop(hwnd, None)
        self._active_speech.discard(hwnd)
        persona.is_napping = False
        if self._selected_hwnd == hwnd:
            self._close_card()

        # Set exit speech
        exit_text = self._get_exit_text()
        persona.set_speech(exit_text)
        if persona.speech_bubble:
            if persona.speech_bubble not in self.all_sprites:
                self.speech_bubbles.add(persona.speech_bubble)
                self.all_sprites.add(persona.speech_bubble)

        # Move to door
        door_center = self._get_door_center()
        persona.set_target(door_center)

        # Play goodbye sound
        self.sounds.play('goodbye', volume=0.4)

        logger.info(f"Persona exiting: {persona.name}")

    def _check_door_proximity(self):
        """Check if any personas are near door and open/close accordingly."""
        door_center = self._get_door_center()
        near_door = False
        distance_threshold_sq = DOOR_PROXIMITY_THRESHOLD ** 2

        for persona in self.personas:
            dx = persona.pos[0] - door_center[0]
            dy = persona.pos[1] - door_center[1]
            distance_sq = dx * dx + dy * dy

            if distance_sq < distance_threshold_sq:
                near_door = True
                break

        # Door logic with sounds
        if near_door and not self._door_was_open:
            self.door.open()
            self.sounds.play('door_open', volume=0.3)
            self._door_was_open = True
        elif not near_door and self._door_was_open:
            self.door.close()
            self.sounds.play('door_close', volume=0.25)
            self._door_was_open = False

    def _remove_exited_personas(self):
        """Remove personas that have completed exit animation."""
        for hwnd in list(self._exiting_personas):
            if hwnd in self._persona_map:
                persona = self._persona_map[hwnd]

                # Check if reached door
                door_center = self._get_door_center()
                dx = persona.pos[0] - door_center[0]
                dy = persona.pos[1] - door_center[1]
                distance_sq = dx * dx + dy * dy  # Skip expensive square root

                if distance_sq < 100 and not persona.is_moving:  # 10 * 10 = 100
                    # Emit exit poof
                    self.particles.emit_exit_poof(persona.pos, count=20)

                    # Remove persona
                    if persona.speech_bubble:
                        persona.speech_bubble.kill()
                    persona.kill()
                    del self._persona_map[hwnd]
                    self._exiting_personas.remove(hwnd)
                    if hwnd in self._last_wander_time:
                        del self._last_wander_time[hwnd]
                    if hwnd in self._last_speech_time:
                        del self._last_speech_time[hwnd]
                    if hwnd in self._speech_display_time:
                        del self._speech_display_time[hwnd]
                    if hwnd in self._persona_spawn_time:
                        del self._persona_spawn_time[hwnd]
                    self._idle_before_active.pop(hwnd, None)
                    logger.info("Persona removed after exit")

    def _claim_spot(self, hwnd, spots):
        """Give a persona the first free spot in a list.

        Returns:
            The spot, or None if all are taken
        """
        for spot in spots:
            if spot not in self._spot_owner:
                self._spot_owner[spot] = hwnd
                return spot
        return None

    def _release_spot(self, hwnd):
        """Free any spot a persona holds."""
        for spot, owner in list(self._spot_owner.items()):
            if owner == hwnd:
                del self._spot_owner[spot]

    def _spot_of(self, hwnd, spots):
        """Return the spot in a list that a persona holds, if any."""
        for spot in spots:
            if self._spot_owner.get(spot) == hwnd:
                return spot
        return None

    def _update_behaviors(self):
        """Send personas to the desk, the sofa or to sleep based on app usage.

        - The focused app works at the desk.
        - Apps idle for a few minutes go sit on the sofa (while there's room).
        - Apps idle for a long time, or with no window showing, doze off on the
          sofa or where they stand.
        - Everyone else wanders around as before.
        """
        now = time.time()
        if now - self._last_behavior_update < BEHAVIOR_UPDATE_INTERVAL:
            return
        self._last_behavior_update = now

        for hwnd, persona in list(self._persona_map.items()):
            if hwnd in self._exiting_personas:
                continue
            window = self._window_info.get(hwnd)
            if window is None:
                continue
            current = self._persona_state.get(hwnd)
            # Let a newcomer finish walking in from the door first
            if current is None and persona.is_moving:
                continue

            if window.is_active:
                desired = 'desk'
            elif not window.on_screen or window.idle_seconds >= NAP_AFTER_SECONDS:
                desired = 'nap'
            elif window.idle_seconds >= SOFA_AFTER_SECONDS:
                desired = 'sofa'
            else:
                desired = 'roam'

            if desired == current:
                continue

            if desired == 'desk':
                self._release_spot(hwnd)
                spot = self._claim_spot(hwnd, DESK_SPOTS)
                if spot:
                    persona.set_target(spot)
                    self._persona_state[hwnd] = 'desk'
                elif current != 'roam':
                    # Desk is full: keep wandering until a spot frees up
                    self._persona_state[hwnd] = 'roam'
                    persona.set_target(self._get_random_position(for_persona=persona))

            elif desired == 'sofa':
                if current in (None, 'roam'):
                    spot = self._claim_spot(hwnd, SOFA_SPOTS)
                    if spot:
                        persona.set_target(spot)
                        self._persona_state[hwnd] = 'sofa'
                    else:
                        # Sofa is full: keep wandering and try again later
                        self._persona_state[hwnd] = 'roam'
                else:
                    self._release_spot(hwnd)
                    self._persona_state[hwnd] = 'roam'
                    persona.set_target(self._get_random_position(for_persona=persona))

            elif desired == 'nap':
                # Keep a sofa seat if we have one, else try for one, else nap in place
                if not self._spot_of(hwnd, SOFA_SPOTS):
                    self._release_spot(hwnd)
                    spot = self._claim_spot(hwnd, SOFA_SPOTS)
                    if spot:
                        persona.set_target(spot)
                self._persona_state[hwnd] = 'nap'

            else:  # roam
                self._release_spot(hwnd)
                if current in ('desk', 'sofa', 'nap'):
                    persona.set_target(self._get_random_position(for_persona=persona))
                self._persona_state[hwnd] = 'roam'

            persona.is_napping = self._persona_state.get(hwnd) == 'nap'

    def _update_idle_wandering(self):
        """Make personas occasionally wander to random positions."""
        current_time = time.time()

        for hwnd, persona in list(self._persona_map.items()):
            # Skip if exiting, moving, or busy at the desk / on the sofa / napping
            if hwnd in self._exiting_personas or persona.is_moving:
                continue
            if self._persona_state.get(hwnd) != 'roam':
                continue

            # Check if enough time has passed since last wander
            last_wander = self._last_wander_time.get(hwnd, 0)
            time_since_wander = current_time - last_wander

            # Random interval with extra variance to prevent synchronization
            next_wander_time = random.uniform(self._wander_interval_min, self._wander_interval_max)
            # Add unique per-persona variance based on hwnd to further desynchronize
            persona_variance = (hwnd % 10) * 0.5  # 0-4.5 seconds variance
            next_wander_time += persona_variance

            if time_since_wander >= next_wander_time:
                # Time to wander! Pick a random position
                new_pos = self._get_random_position(for_persona=persona)
                persona.set_target(new_pos)
                self._last_wander_time[hwnd] = current_time
                logger.debug(f"Persona {persona.name} wandering to new position")

    def _update_idle_speech(self):
        """Make non-active personas occasionally say idle things."""
        current_time = time.time()

        for hwnd, persona in list(self._persona_map.items()):
            # Skip if exiting, active (active personas have their own speech) or asleep
            if hwnd in self._exiting_personas or persona.is_active:
                continue
            if self._persona_state.get(hwnd) == 'nap':
                continue

            # Check if enough time has passed since last idle speech
            last_speech = self._last_speech_time.get(hwnd, 0)
            time_since_speech = current_time - last_speech

            # Random interval with extra variance to prevent synchronization
            next_speech_time = random.uniform(self._speech_interval_min, self._speech_interval_max)
            # Add unique per-persona variance based on hwnd to further desynchronize
            persona_variance = (hwnd % 15) * 2.0  # 0-28 seconds variance
            next_speech_time += persona_variance

            if time_since_speech >= next_speech_time:
                # Time to say something! Get random idle text
                idle_text = self._get_idle_text(hwnd)
                persona.set_speech(idle_text)
                if persona.speech_bubble:
                    if persona.speech_bubble not in self.all_sprites:
                        self.speech_bubbles.add(persona.speech_bubble)
                        self.all_sprites.add(persona.speech_bubble)
                self._last_speech_time[hwnd] = current_time
                self._speech_display_time[hwnd] = current_time  # Track when speech was displayed
                logger.debug(f"Persona {persona.name} saying: {idle_text}")

    def _clear_expired_speech(self):
        """Clear speech bubbles that have been displayed for too long."""
        current_time = time.time()

        for hwnd, persona in list(self._persona_map.items()):
            # Skip if exiting or active (active personas manage their own speech)
            if hwnd in self._exiting_personas or persona.is_active:
                continue

            # Check if this persona has speech displayed
            if hwnd in self._speech_display_time and persona.speech_text:
                display_time = self._speech_display_time[hwnd]
                time_displayed = current_time - display_time

                # Clear speech if it's been displayed too long
                if time_displayed >= self._speech_duration:
                    persona.set_speech(None)
                    if persona.speech_bubble:
                        persona.speech_bubble.kill()
                    del self._speech_display_time[hwnd]
                    logger.debug(f"Cleared expired speech for {persona.name}")

    def _draw_stats_panel_background(self, panel_x, panel_y, panel_width, panel_height):
        """Draw the stats panel background with shadow and gradient."""
        # Drop shadow
        shadow_offset = 8
        shadow_rect = pygame.Rect(panel_x + shadow_offset, panel_y + shadow_offset, panel_width, panel_height)
        shadow_surf = pygame.Surface((panel_width, panel_height), pygame.SRCALPHA)
        pygame.draw.rect(shadow_surf, (0, 0, 0, 80), shadow_surf.get_rect(), border_radius=20)
        self.screen.blit(shadow_surf, (panel_x + shadow_offset, panel_y + shadow_offset))

        # Panel background
        panel_rect = pygame.Rect(panel_x, panel_y, panel_width, panel_height)
        pygame.draw.rect(self.screen, (255, 255, 255), panel_rect, border_radius=20)

        # Gradient header
        header_height = 70
        gradient_surf = pygame.Surface((panel_width, header_height), pygame.SRCALPHA)
        for i in range(header_height):
            alpha = int(20 * (1 - i / header_height))
            color = (180, 200, 220, alpha)
            pygame.draw.rect(gradient_surf, color, (0, i, panel_width, 1))

        # Mask for rounded corners
        mask_surf = pygame.Surface((panel_width, header_height), pygame.SRCALPHA)
        pygame.draw.rect(mask_surf, (255, 255, 255, 255), (0, 0, panel_width, header_height), border_radius=20)
        gradient_surf.blit(mask_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        self.screen.blit(gradient_surf, (panel_x, panel_y))

        # Border
        pygame.draw.rect(self.screen, (100, 140, 180), panel_rect, 4, border_radius=20)

    def _draw_stats_header(self, panel_x, panel_y, panel_width, panel_height):
        """Draw stats overlay title and close instruction."""
        # Title
        title_font = get_font(52)
        title_surf = title_font.render("App Usage Statistics", True, (40, 60, 80))
        title_rect = title_surf.get_rect(center=(SCREEN_WIDTH // 2, panel_y + 34))
        self.screen.blit(title_surf, title_rect)

        # Close instruction
        close_surf = render_text("Click anywhere to close", 22, (140, 140, 140))
        close_rect = close_surf.get_rect(center=(SCREEN_WIDTH // 2, panel_y + panel_height - 20))
        self.screen.blit(close_surf, close_rect)

    def _draw_stats_tabs(self, panel_y):
        """Draw the period tabs. Without saved stats there's only this session."""
        self._stats_tab_rects = []
        if not self.tracker.stats:
            return
        width, height = 120, 26
        x = (SCREEN_WIDTH - width * len(STATS_PERIODS)) // 2
        for i, (label, _) in enumerate(STATS_PERIODS):
            tab = pygame.Rect(x + i * width, panel_y + 60, width - 6, height)
            selected = i == self._stats_period
            pygame.draw.rect(self.screen, CARD_BUTTON_COLOR if selected else (228, 234, 241), tab, border_radius=13)
            text = render_text(label, 20, (255, 255, 255) if selected else (90, 110, 130))
            self.screen.blit(text, text.get_rect(center=tab.center))
            self._stats_tab_rects.append(tab)

    def _handle_stats_click(self, mouse_pos):
        """Switch period if a tab was clicked, otherwise close the stats panel."""
        for i, tab in enumerate(self._stats_tab_rects):
            if tab.collidepoint(mouse_pos):
                self._stats_period = i
                return
        self.show_stats = False

    def _get_stats_rows(self):
        """Get the usage rows for the selected period, most focused first.

        Returns:
            List of dicts with name, app, open, active (seconds) and is_active
        """
        windows = self.tracker.get_all_windows()
        days = STATS_PERIODS[self._stats_period][1]
        if days is None:
            rows = [{
                'name': self.personification_manager.get_persona_for_window(
                    w.hwnd, w.title, w.process_name)[0],
                'app': get_app_name(w.process_name),
                'open': w.total_open_time.total_seconds(),
                'active': w.active_time.total_seconds(),
                'is_active': w.is_active and w.is_visible,
            } for w in windows]
        else:
            active_apps = {get_app_name(w.process_name) for w in windows if w.is_active and w.is_visible}
            rows = [{
                'name': app, 'app': app, 'open': t['open'], 'active': t['active'],
                'is_active': app in active_apps,
            } for app, t in self.tracker.stats.get_totals(days).items()]
        return sorted(rows, key=lambda r: (r['active'], r['open']), reverse=True)

    def _draw_stats_table_header(self, panel_x, panel_y):
        """Draw the stats table column headers."""
        y_offset = panel_y + 98
        header_font = get_font(26)
        headers = ["App", "Total Time", "Active Time", "Focus %"]
        x_positions = [panel_x + 70, panel_x + 290, panel_x + 440, panel_x + 595]

        for i, header in enumerate(headers):
            header_surf = header_font.render(header, True, (60, 80, 100))
            self.screen.blit(header_surf, (x_positions[i], y_offset))

        # Decorative divider
        gradient_line_y = y_offset + 30
        for i in range(3):
            alpha = 100 - i * 30
            pygame.draw.line(self.screen, (100, 140, 180, alpha),
                           (panel_x + 25, gradient_line_y + i),
                           (panel_x + 750 - 25, gradient_line_y + i), 1)

        return y_offset + 45, x_positions

    def _draw_stats_overlay(self):
        """Draw the stats overlay showing app usage times."""
        # Semi-transparent background overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        pygame.draw.rect(overlay, (0, 0, 0, 200), overlay.get_rect())
        self.screen.blit(overlay, (0, 0))

        # Panel dimensions
        panel_width = 750
        panel_height = 500
        panel_x = (SCREEN_WIDTH - panel_width) // 2
        panel_y = (SCREEN_HEIGHT - panel_height) // 2

        # Draw panel components
        self._draw_stats_panel_background(panel_x, panel_y, panel_width, panel_height)
        self._draw_stats_header(panel_x, panel_y, panel_width, panel_height)
        self._draw_stats_tabs(panel_y)
        y_offset, x_positions = self._draw_stats_table_header(panel_x, panel_y)

        rows = self._get_stats_rows()
        if not rows:
            empty = render_text("Nothing recorded yet", 24, (140, 140, 140))
            self.screen.blit(empty, empty.get_rect(center=(SCREEN_WIDTH // 2, panel_y + panel_height // 2)))

        # Setup fonts and rendering parameters
        stats_font = get_font(24)
        line_height = 38

        # Display each app with enhanced visuals
        for idx, row in enumerate(rows[:STATS_MAX_ROWS]):
            persona_name = row['name']
            total_seconds = int(row['open'])
            active_seconds = int(row['active'])
            total_time_str = format_timedelta(timedelta(seconds=total_seconds))
            active_time_str = format_timedelta(timedelta(seconds=active_seconds))

            # Alternate row colors with gradient
            if idx % 2 == 0:
                row_rect = pygame.Rect(panel_x + 25, y_offset - 6, panel_width - 50, line_height)
                pygame.draw.rect(self.screen, (245, 248, 252), row_rect, border_radius=8)

            # Highlight active app
            if row['is_active']:
                row_rect = pygame.Rect(panel_x + 25, y_offset - 6, panel_width - 50, line_height)
                pygame.draw.rect(self.screen, (255, 250, 220), row_rect, border_radius=8)
                pygame.draw.rect(self.screen, (255, 215, 0), row_rect, 2, border_radius=8)

            # Draw the same character as in the house view
            sprite = Persona.get_character_sprite(row['app'])
            if sprite:
                self.screen.blit(pygame.transform.scale(sprite, (24, 24)), (panel_x + 40, y_offset - 2))

            # Draw app name (truncate to prevent overflow)
            max_name_length = 20
            display_name = persona_name[:max_name_length]
            if len(persona_name) > max_name_length:
                display_name = display_name[:-1] + "…"
            name_surf = stats_font.render(display_name, True, (40, 40, 40))
            self.screen.blit(name_surf, (x_positions[0], y_offset + 2))

            # Draw times with icons
            total_surf = stats_font.render(total_time_str, True, (60, 90, 120))
            self.screen.blit(total_surf, (x_positions[1], y_offset + 2))

            active_surf = stats_font.render(active_time_str, True, (80, 140, 80))
            self.screen.blit(active_surf, (x_positions[2], y_offset + 2))

            # Progress bar showing active/total ratio
            bar_width = 80
            bar_height = 12
            bar_x = x_positions[3]
            bar_y = y_offset + 6

            # Background bar
            pygame.draw.rect(self.screen, (220, 220, 220),
                           (bar_x, bar_y, bar_width, bar_height), border_radius=6)

            # Active time bar
            if total_seconds > 0:
                ratio = min(active_seconds / total_seconds, 1.0)
                active_bar_width = int(bar_width * ratio)

                # Gradient color based on ratio
                if ratio > 0.7:
                    bar_color = (100, 200, 100)  # Green for high usage
                elif ratio > 0.3:
                    bar_color = (255, 180, 0)    # Orange for medium
                else:
                    bar_color = (180, 180, 200)  # Gray for low

                if active_bar_width > 0:
                    pygame.draw.rect(self.screen, bar_color,
                                   (bar_x, bar_y, active_bar_width, bar_height), border_radius=6)

                # Percentage text (right-aligned within remaining space)
                percent_text = f"{int(ratio * 100)}%"
                percent_font = get_font(18)
                percent_surf = percent_font.render(percent_text, True, (100, 100, 100))
                # Position with right margin
                percent_x = min(bar_x + bar_width + 8, panel_x + panel_width - 50)
                self.screen.blit(percent_surf, (percent_x, y_offset + 4))

            y_offset += line_height

    def _update_daylight(self):
        """Match the light in the house to the time of day."""
        now = time.time()
        if not DAY_NIGHT_CYCLE or now - self._last_light_update < LIGHT_UPDATE_INTERVAL:
            return
        self._last_light_update = now
        darkness = get_darkness(datetime.now())
        if darkness != self._darkness:
            self._darkness = darkness
            self._light_map = create_light_map(
                LIT_RECT.size, darkness,
                (LAMP_POS[0] - LIT_RECT.x, LAMP_POS[1] - LIT_RECT.y),
                (MONITOR_POS[0] - LIT_RECT.x, MONITOR_POS[1] - LIT_RECT.y))

    def _persona_at(self, pos):
        """Find the persona under a screen position.

        Args:
            pos: Mouse position (x, y)

        Returns:
            hwnd of the closest persona under the point, or None
        """
        best, best_dist = None, None
        for hwnd, persona in self._persona_map.items():
            if hwnd in self._exiting_personas:
                continue
            # Hit box covers the character and its name label
            dx = pos[0] - persona.pos[0]
            dy = pos[1] - persona.pos[1]
            if abs(dx) <= 28 and -45 <= dy <= 25:
                dist = dx * dx + (dy + 10) ** 2
                if best_dist is None or dist < best_dist:
                    best, best_dist = hwnd, dist
        return best

    def _open_card(self, hwnd):
        """Show the details card for a persona."""
        self._selected_hwnd = hwnd
        self._card_message = None
        self.sounds.play('footstep', volume=0.3)
        logger.info(f"Opened details for {self._persona_map[hwnd].name}")

    def _close_card(self):
        """Hide the details card."""
        self._selected_hwnd = None
        self._card_rect = None
        self._card_button_rect = None
        self._card_message = None

    def _switch_to_selected(self):
        """Bring the selected persona's app to the front."""
        hwnd = self._selected_hwnd
        if hwnd is None:
            return
        self.tracker.activate_window(hwnd)
        self._pending_switch = {'hwnd': hwnd, 'started': time.time(), 'retried': False}

    def _update_pending_switch(self):
        """Confirm that a requested app came to the front, retrying once if not.

        The system can accept a request and then ignore it, so the only
        reliable answer is to look at which app is in front.
        """
        switch = self._pending_switch
        if switch is None:
            return
        hwnd = switch['hwnd']
        elapsed = time.time() - switch['started']
        if self.tracker.is_frontmost(hwnd):
            self._pending_switch = None
            logger.info(f"Switched to {hwnd} after {elapsed:.1f}s (retried: {switch['retried']})")
        elif elapsed >= SWITCH_GIVE_UP_AFTER:
            self._pending_switch = None
            logger.warning(f"Could not switch to {hwnd}")
            if self._selected_hwnd == hwnd:
                self._card_message = ("Couldn't switch to this app", time.time())
        elif elapsed >= SWITCH_RETRY_AFTER and not switch['retried']:
            switch['retried'] = True
            self.tracker.activate_window(hwnd, force=True)

    def _handle_card_click(self, mouse_pos):
        """Handle a click while the card is open.

        Returns:
            True if the click was used by the card
        """
        if self._selected_hwnd is None:
            return False
        if self._card_button_rect and self._card_button_rect.collidepoint(mouse_pos):
            self._switch_to_selected()
            return True
        if self._card_rect and self._card_rect.collidepoint(mouse_pos):
            return True
        clicked = self._persona_at(mouse_pos)
        self._close_card()
        # Clicking another persona switches the card to it
        if clicked is not None:
            self._open_card(clicked)
            return True
        return False

    def _update_cursor(self, mouse_pos):
        """Show a hand cursor over clickable personas and the card button."""
        if self.show_stats:
            over = any(tab.collidepoint(mouse_pos) for tab in self._stats_tab_rects)
        else:
            over = self._persona_at(mouse_pos) is not None or (
                self._card_button_rect is not None and self._card_button_rect.collidepoint(mouse_pos))
        if over != self._hand_cursor:
            self._hand_cursor = over
            try:
                pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if over else pygame.SYSTEM_CURSOR_ARROW)
            except Exception:
                pass  # Some platforms don't support system cursors

    def _draw_selection_ring(self):
        """Draw a ring at the feet of the selected persona."""
        persona = self._persona_map.get(self._selected_hwnd)
        if persona is None:
            return
        pulse = (math.sin(time.time() * 4) + 1) / 2
        ring = pygame.Surface((70, 24), pygame.SRCALPHA)
        pygame.draw.ellipse(ring, (70, 120, 180, int(120 + 100 * pulse)), ring.get_rect(), 3)
        self.screen.blit(ring, ring.get_rect(center=(persona.pos[0], persona.pos[1] + 32)))

    def _draw_persona_card(self):
        """Draw the details card for the selected persona."""
        hwnd = self._selected_hwnd
        persona = self._persona_map.get(hwnd)
        window = self._window_info.get(hwnd)
        if persona is None or window is None or hwnd in self._exiting_personas:
            self._close_card()
            return

        # Place the card beside the persona, kept on screen and above the buttons
        x = persona.pos[0] + 45
        if x + CARD_WIDTH > SCREEN_WIDTH - 10:
            x = persona.pos[0] - 45 - CARD_WIDTH
        y = persona.pos[1] - CARD_HEIGHT // 2
        y = max(10, min(y, SCREEN_HEIGHT - CARD_HEIGHT - 80))
        card = pygame.Rect(int(x), int(y), CARD_WIDTH, CARD_HEIGHT)
        self._card_rect = card

        # Shadow, background, border
        shadow = pygame.Surface(card.size, pygame.SRCALPHA)
        pygame.draw.rect(shadow, (0, 0, 0, 70), shadow.get_rect(), border_radius=14)
        self.screen.blit(shadow, (card.x + 5, card.y + 5))
        pygame.draw.rect(self.screen, (255, 255, 255), card, border_radius=14)
        pygame.draw.rect(self.screen, CARD_BORDER_COLOR, card, 3, border_radius=14)

        pad = 16
        title_font = get_font(30)
        small_font = get_font(20)
        row_font = get_font(21)

        # Name and app
        title = title_font.render(persona.name, True, CARD_TITLE_COLOR)
        self.screen.blit(title, (card.x + pad, card.y + 14))
        app_line = window.process_name
        if window.window_count > 1 and window.on_screen:
            app_line += f"  \u00b7  {window.window_count} windows"
        self.screen.blit(small_font.render(app_line, True, CARD_LABEL_COLOR), (card.x + pad, card.y + 38))

        # Status with a colored dot
        state = self._persona_state.get(hwnd, 'roam')
        status_text, status_color = STATE_DESCRIPTIONS.get(state, STATE_DESCRIPTIONS['roam'])
        if window.is_active:
            status_text, status_color = "Focused right now", (220, 170, 30)
        elif not window.on_screen:
            status_text = "Napping (no window showing)"
        pygame.draw.circle(self.screen, status_color, (card.x + pad + 5, card.y + 64), 5)
        self.screen.blit(row_font.render(status_text, True, CARD_VALUE_COLOR), (card.x + pad + 16, card.y + 57))

        # Usage rows
        open_s = window.total_open_time.total_seconds()
        focus_pct = int(100 * window.active_time.total_seconds() / open_s) if open_s > 0 else 0
        if window.is_active:
            last_used = "now"
        elif window.idle_seconds < 60:
            last_used = "just now"
        else:
            last_used = f"{format_duration_words(window.idle_seconds)} ago"
        rows = [
            ("Open for", format_timedelta(window.total_open_time)),
            ("Focused for", f"{format_timedelta(window.active_time)} ({focus_pct}%)"),
            ("Last used", last_used),
        ]
        if window.title and window.title != window.process_name:
            rows.append(("Window", window.title))
        row_y = card.y + 82
        for label, value in rows:
            self.screen.blit(row_font.render(label, True, CARD_LABEL_COLOR), (card.x + pad, row_y))
            value_surf = row_font.render(value, True, CARD_VALUE_COLOR)
            max_w = CARD_WIDTH - 2 * pad - 100
            if value_surf.get_width() > max_w:
                # Trim long window titles to fit
                while value and row_font.size(value + "...")[0] > max_w:
                    value = value[:-1]
                value_surf = row_font.render(value + "...", True, CARD_VALUE_COLOR)
            self.screen.blit(value_surf, (card.x + pad + 100, row_y))
            row_y += 20

        # "Switch to" button, or a message if switching failed
        button = pygame.Rect(card.x + pad, card.bottom - 42, CARD_WIDTH - 2 * pad, 30)
        self._card_button_rect = button
        if self._card_message and time.time() - self._card_message[1] < 2.5:
            label, color = self._card_message[0], (170, 170, 170)
        else:
            self._card_message = None
            hover = button.collidepoint(pygame.mouse.get_pos())
            label = f"Switch to {window.process_name}"
            color = CARD_BUTTON_HOVER_COLOR if hover else CARD_BUTTON_COLOR
        pygame.draw.rect(self.screen, color, button, border_radius=8)
        label_surf = row_font.render(label, True, (255, 255, 255))
        self.screen.blit(label_surf, label_surf.get_rect(center=button.center))

    def render(self):
        """Render the scene."""
        # House and furniture (static layer)
        self.screen.blit(self._background_surface, (0, 0))

        # Ring under the selected persona
        if self._selected_hwnd is not None:
            self._draw_selection_ring()

        # Door and personas, then the light, then speech bubbles so they stay bright
        self.screen.blits([(s.image, s.rect) for s in self.all_sprites if not isinstance(s, SpeechBubble)])
        if self._light_map:
            self.screen.blit(self._light_map, LIT_RECT, special_flags=pygame.BLEND_RGB_MULT)
        self.screen.blits([(s.image, s.rect) for s in self.all_sprites if isinstance(s, SpeechBubble)])

        # Particles (on top)
        self.particles.draw(self.screen)

        # Persona details card
        if self._selected_hwnd is not None:
            self._draw_persona_card()

        # UI elements
        self.mute_button.draw(self.screen)
        self.stats_button.draw(self.screen)
        self.always_on_top_button.draw(self.screen)

        # Stats overlay (if enabled)
        if self.show_stats:
            self._draw_stats_overlay()

    def run(self):
        """Main game loop."""
        running = True

        while running:
            dt = self.clock.tick(FPS) / 1000.0  # Delta time in seconds

            # Event handling
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                elif event.type == pygame.MOUSEBUTTONDOWN:
                    if event.button == 1:  # Left click
                        mouse_pos = event.pos

                        # Stats overlay is showing: switch tab, or close it
                        if self.show_stats:
                            self._handle_stats_click(mouse_pos)
                            continue

                        # Details card: switch button, clicks inside, or close
                        if self._handle_card_click(mouse_pos):
                            continue

                        # Check stats button
                        if self.stats_button.handle_click(mouse_pos):
                            self.show_stats = True
                            logger.info("Stats overlay opened")
                            continue

                        # Check mute button
                        if self.mute_button.handle_click(mouse_pos):
                            self.mute_button.toggle()
                            self.sounds.toggle_mute()
                            logger.info(f"Sound {'muted' if self.mute_button.is_muted else 'unmuted'}")
                            continue

                        # Check always-on-top button
                        if self.always_on_top_button.handle_click(mouse_pos):
                            self.always_on_top_button.toggle()
                            set_window_always_on_top(self.always_on_top_button.is_pinned)
                            logger.info(f"Always on top {'enabled' if self.always_on_top_button.is_pinned else 'disabled'}")
                            continue

                        # Click a persona to see its details
                        clicked = self._persona_at(mouse_pos)
                        if clicked is not None:
                            self._open_card(clicked)

            # Update button hover states
            mouse_pos = pygame.mouse.get_pos()
            self.mute_button.update(mouse_pos)
            self.stats_button.update(mouse_pos)
            self.always_on_top_button.update(mouse_pos)
            self._update_cursor(mouse_pos)

            # Get latest window data
            windows = self.tracker.get_all_windows()
            self.update(windows)

            # Process initial queue for staggered entry
            self._process_initial_queue()

            # Update sprites (pass dust emission callback)
            for sprite in self.all_sprites:
                if isinstance(sprite, Persona):
                    should_emit_glow = sprite.update(dt, emit_dust_callback=self.particles.emit_dust)
                    # Emit active glow based on timer (not random chance)
                    if should_emit_glow:
                        self.particles.emit_active_glow((sprite.pos[0], sprite.pos[1] - 30))
                else:
                    sprite.update(dt)

            # Update particles
            self.particles.update(dt)

            # Door logic
            self._check_door_proximity()

            # Remove exited personas
            self._remove_exited_personas()

            # Day and night
            self._update_daylight()

            # Check on a requested app switch
            self._update_pending_switch()

            # Desk / sofa / nap behaviour
            self._update_behaviors()

            # Update idle wandering
            self._update_idle_wandering()

            # Update idle speech
            self._update_idle_speech()

            # Clear expired speech bubbles
            self._clear_expired_speech()

            # Render
            self.render()

            # Display FPS
            fps_text = f"FPS: {int(self.clock.get_fps())}"
            fps_surf = render_text(fps_text, FPS_FONT_SIZE, FPS_TEXT_COLOR)
            self.screen.blit(fps_surf, FPS_DISPLAY_POS)

            pygame.display.flip()

        pygame.quit()
