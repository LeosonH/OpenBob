# OpenBob - Watch Your Apps and Windows Do Things

A cross-platform Python application for tracking open windows (Windows & macOS) with an immersive "House View" visualization that brings your computer usage to life!

<img src="https://raw.githubusercontent.com/LeosonH/OpenBob/refs/heads/main/misc/openbob.gif" width="720" alt="Apps as pixel-art characters in a house, by day and night" />

## Features

### House View
Watch your apps come alive as personas:

- **Open an app** - Someone enters through the door
- **Close an app** - They say goodbye and exit through the door
- **Active window** - Golden outline with floating sparkles
- **Idle time** - Characters wander around the house naturally
- **At the desk** - The app you're using works behind a laptop at the desk
- **On the sofa** - Apps you haven't touched in a few minutes take a seat (three fit)
- **Napping** - Apps idle for 15+ minutes doze off with floating "z"s. On macOS, so do apps that are running with no window showing (minimized, closed, or on another Space); they leave when you quit them
- **Click a persona** - See its app, status, open time, focus time and when you last used it, and jump to the app with **Switch to**
- **Window badge** - A red badge shows how many windows an app has open (macOS, when titles are hidden)
- **A look of its own** - Each app's skin, clothes, hair and hat come from its name, so Slack looks like Slack on every launch
- **Little movements** - Characters walk, breathe, blink, sit, and lie down to sleep
- **Day and night** - The sky in the windows follows the clock; in the evening the house dims and the lamps come on (`DAY_NIGHT_CYCLE` in `config.py`, hours in `gui/daylight.py`)
- **Speech bubbles** - See what they're saying in real-time

**Speech System (currently hardcoded):**
- **Entry**: "Hello everyone!", "Just arrived!", "Knock knock!" (when app opens, after initial load)
- **Active**: "Check this out!", "In the zone!", "Pay attention to me!" (when focused)
- **Idle**: "Just hanging out", "What's everyone up to?", "Yawn..." (random, 30-90s intervals)
- **Exit**: "Goodbye!", "See you later!", "Peace out!" (when closing)
- **About you**: Idle lines often use real usage, like "Nobody's clicked me in 25 minutes...", "I've been open for 2 hours!" or "I've got 3 windows open!", plus a few time-of-day lines
- **Welcome back**: Refocus an app after 10+ minutes away and it greets you ("Missed me? It's been 40 minutes!")
- **Staggered timing**: Each persona has independent speech intervals to prevent coordination
- **Grace period**: 3-second delay before new apps can speak

## Project Structure

```
window-tracker/
├── main.py                         # Application entry point
├── config.py                       # Configuration constants
├── requirements.txt                # Platform-specific dependencies
├── assets/
│   └── Spritesheet/               # Kenney roguelike character sprites
│       └── roguelikeChar_transparent.png
├── core/
│   ├── data_models.py             # WindowInfo dataclass
│   ├── window_tracker_base.py     # Abstract tracker interface
│   ├── window_tracker_windows.py  # Windows implementation (win32gui)
│   ├── window_tracker_macos.py    # macOS implementation (Quartz/AppKit)
│   ├── window_tracker_factory.py  # Platform detection & creation
│   ├── time_tracker.py            # Background thread tracking
│   ├── stats_store.py             # Daily totals saved to disk
│   ├── personification.py         # Persona generation & friendly names
│   └── simulation.py              # Test simulation mode
├── gui/
│   ├── pygame_house_view.py       # Main house visualization (60 FPS)
│   ├── scene.py                   # Pixel art: room, furniture, door, panels, icons
│   ├── pygame_sprites.py          # Sprite classes (Persona, Door, Speech)
│   ├── daylight.py                # Day and night lighting
│   ├── fonts.py                   # Shared font and text cache
│   ├── sprite_loader.py           # Sprite sheet loader & character manager
│   ├── pygame_particles.py        # Particle system (optimized)
│   └── pygame_sounds.py           # Procedural sound generation
└── utils/
    ├── formatters.py              # Time formatting helpers
    └── logger.py                  # Logging setup
```

## Installation

### Requirements
- **Windows** or **macOS**
- Python 3.10+

### Setup

```bash
# Install dependencies (automatically installs platform-specific packages)
pip install -r requirements.txt

# Windows only: Post-install for pywin32 (if needed)
python Scripts/pywin32_postinstall.py -install
```

**Platform-Specific Notes:**

- **Windows**: Uses Windows API via `pywin32` and `psutil`
- **macOS**: Uses Quartz and AppKit frameworks via `pyobjc`
  - No permissions needed: each app appears under its app name, with one persona per app (a red badge shows how many windows it has open)
  - Optional: to see real window titles (and one persona per window), allow the app you run Python from (e.g. Terminal) in System Settings → Privacy & Security → Screen Recording, then restart it

## Running the Application

```bash
python main.py
```

**Controls:**
- **ESC** - Exit application
- **Click a persona** - Show its details card; click elsewhere to close
- **Stats Button** (bottom-left) - View app usage statistics
- **Always On Top Button** (bottom-center) - Toggle always-on-top mode
- **Mute Button** (bottom-right) - Toggle sound on/off

**Configuration:**
- Edit `config.py` to change default settings
- `ALWAYS_ON_TOP = True/False` - Start with window always on top
- `SHOW_FPS = True/False` - Show the frame rate in the corner (off by default)


## Usage Statistics

Click the **Stats** button (bottom-left) and pick **Today**, **Last 7 days** or **This session** to view:
- **App names** with matching sprite icons from house view
- **Total open time** - How long each app has been running
- **Active time** - How long each app has been focused
- **Focus %** - Visual progress bar showing (active ÷ total) × 100
- **Color-coded bars**:
  - Green (>70%) - High focus (actively used most of the time)
  - Orange (30-70%) - Medium focus (moderate attention)
  - Gray (<30%) - Low focus (mostly idle/background)
- Shows top 8 apps, most focused first
- Golden highlight for currently active app
- Same sprites as house view for visual consistency

Daily totals are saved every minute and when you quit, on your computer only. The file holds app names and seconds, never window titles. Delete it to start over:
- **macOS**: `~/Library/Application Support/OpenBob/stats.json`
- **Windows**: `%APPDATA%\OpenBob\stats.json`


## How It Works

### Window Tracking
- **Platform abstraction layer** - factory creates appropriate tracker for OS
- **Windows**: Uses `win32gui` to enumerate windows, `GetForegroundWindow()` for active window
- **macOS**: Uses `CGWindowListCopyWindowInfo` (Quartz) and `NSWorkspace` (AppKit)
- Polls every 1 second for updates
- Filters out system windows, toolbars, and the tracker itself
- **Self-exclusion**: App doesn't track its own window

### Time Tracking
- **Total Open Time**: Wall clock time since window appeared
- **Active Time**: Cumulative focus time. Doesn't count while the computer sleeps, or after 5 minutes without keyboard or mouse input (`AWAY_AFTER_SECONDS` in `config.py`)
- Background thread with thread-safe dict
- Mutex locks prevent race conditions

## Customization

### Toggle Sound
Click the **Mute** button (bottom-right) or edit config:
```python
# In gui/pygame_house_view.py
self.sounds = SoundManager(enabled=False)
```

### Adjust Volumes
```python
self.sounds.play('hello', volume=0.8)      # Louder
self.sounds.play_ambient(volume=0.02)      # Quieter
```

### Change Movement Speed
In `gui/pygame_sprites.py`:
```python
self.move_progress += dt * 1.2  # Faster (default: 0.3)
```

### Adjust Wandering Frequency
In `gui/pygame_house_view.py` (`__init__`):
```python
self._wander_interval_min = 5.0   # More frequent (default: 12.0)
self._wander_interval_max = 15.0  # (default: 40.0)
```

### Adjust Idle Speech Frequency
In `gui/pygame_house_view.py` (`__init__`):
```python
self._speech_interval_min = 10.0  # More frequent (default: 30.0)
self._speech_interval_max = 30.0  # (default: 90.0)
self._speech_duration = 8.0       # Longer display (default: 5.0)
```

### Adjust Desk / Sofa / Nap Timing
At the top of `gui/pygame_house_view.py` (module-level constants):
```python
SOFA_AFTER_SECONDS = 3 * 60            # Idle apps sit on the sofa
NAP_AFTER_SECONDS = 15 * 60            # Long-idle apps doze off
RETURN_GREETING_AFTER_SECONDS = 10 * 60
CONTEXT_SPEECH_CHANCE = 0.6            # How often idle lines use real usage data
```

### Redecorate
The room is drawn in `gui/scene.py` on a 300x200 canvas and enlarged 3x to match the characters. Furniture positions are at the top of the file (`SOFA`, `DESK`, `RUG`, `WINDOWS`...), and seats follow `SOFA_SEATS` and `DESK_SEATS`. If you move the desk or the corner plants, update `OBSTACLES` in `gui/pygame_house_view.py` too, so nobody wanders into them.

### Add Custom Speech Lines
At the top of `gui/pygame_house_view.py` (module-level constants):
```python
ENTRY_TEXT_OPTIONS = [
    "Hello everyone!",
    "Custom entry message!",
    # Add your own messages
]

IDLE_TEXT_OPTIONS = [
    "Just hanging out",
    "Custom idle message!",
    # Add your own messages
]
```

### Always On Top
- Click the **Pin** button (bottom-center) to toggle at runtime
- Or set default in `config.py`: `ALWAYS_ON_TOP = True`

## Logging

Logs written to `window_tracker.log`:
- Window tracking events
- Persona creation/removal
- Animation states
- Button interactions
- Errors and warnings

## What to do with this?

- Watch your workflow patterns emerge
- See which apps dominate your "house"
- Use as a productivity awareness tool
- Show it off to colleagues
- Make it a game to minimize house population
- Notice how apps naturally spread out over time
- Track your most-used apps with the stats overlay

## Notes

- **Windows & macOS supported**
- Windows: Tested on Windows 10/11
- macOS: Requires accessibility permissions for window tracking
- Some security software may need to whitelist the app
- Does **not** capture window content, only titles
- Safe and privacy-focused
- **Self-exclusion**: The tracker doesn't track itself
- Linux: Not currently supported (PRs welcome!)

## License

Creative Commons CC0 1.0

## Credits

- pygame-ce
- **Character sprites** from [Kenney's Roguelike Pack](https://kenney.nl/assets/roguelike-characters) (CC0 License)
