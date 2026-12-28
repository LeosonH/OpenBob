"""Daily app usage totals, saved to a local file so they survive restarts."""
import copy
import json
import logging
import os
import sys
import threading
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# {"2026-01-31": {"Slack": {"open": seconds, "active": seconds}}}
Days = Dict[str, Dict[str, Dict[str, float]]]


def get_default_path() -> Path:
    """Get where the stats file lives on this platform."""
    if sys.platform == 'darwin':
        base = Path.home() / 'Library' / 'Application Support'
    elif sys.platform == 'win32':
        base = Path(os.environ.get('APPDATA') or Path.home() / 'AppData' / 'Roaming')
    else:
        base = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share')
    return base / 'OpenBob' / 'stats.json'


def _add(days: Days, day: str, app: str, open_seconds: float, active_seconds: float):
    """Add time to an app's total for a day."""
    totals = days.setdefault(day, {}).setdefault(app, {'open': 0.0, 'active': 0.0})
    totals['open'] += open_seconds
    totals['active'] += active_seconds


class StatsStore:
    """Accumulates usage per app and day, and saves it to disk.

    Only app names and seconds are stored, never window titles.
    """

    def __init__(self, path: Optional[Path] = None):
        """Load saved totals.

        Args:
            path: Stats file (defaults to the platform's app data folder)
        """
        self.path = Path(path) if path else get_default_path()
        self._lock = threading.Lock()
        self._pending: Days = {}  # Recorded since the last save
        self._saved: Days = {}
        self._rebuild = False  # File was damaged: write it anew from memory
        try:
            self._saved = self._read()
        except ValueError:
            self._set_aside_damaged_file()
        except OSError as e:
            logger.warning(f"Could not read stats from {self.path}: {e}")

    def record(self, app: str, open_seconds: float, active_seconds: float):
        """Add time to an app's total for today."""
        if open_seconds <= 0 and active_seconds <= 0:
            return
        with self._lock:
            _add(self._pending, date.today().isoformat(), app, open_seconds, active_seconds)

    def get_totals(self, days: int = 1) -> Dict[str, Dict[str, float]]:
        """Get per-app totals for the last days, including today.

        Args:
            days: Number of days (1 = today only)

        Returns:
            {app: {"open": seconds, "active": seconds}}
        """
        today = date.today()
        totals: Days = {}
        with self._lock:
            for offset in range(days):
                day = (today - timedelta(days=offset)).isoformat()
                for source in (self._saved, self._pending):
                    for app, t in source.get(day, {}).items():
                        _add(totals, 'all', app, t['open'], t['active'])
        return totals.get('all', {})

    def save(self):
        """Merge what was recorded since the last save into the file.

        Re-reads the file first, so two running copies don't erase each
        other's totals.
        """
        with self._lock:
            if not self._pending:
                return
            try:
                try:
                    days = self._read()
                except ValueError:
                    self._set_aside_damaged_file()
                    self._rebuild = True
                if self._rebuild:
                    days = copy.deepcopy(self._saved)
                for day, apps in self._pending.items():
                    for app, t in apps.items():
                        _add(days, day, app, t['open'], t['active'])
                self._write(days)
            except OSError as e:
                # Keep the pending totals and try again at the next save
                logger.warning(f"Could not save stats to {self.path}: {e}")
                return
            self._saved = days
            self._pending = {}
            self._rebuild = False

    def _read(self) -> Days:
        """Read the stats file.

        Raises:
            ValueError: If the file is damaged
            OSError: If it can't be read
        """
        try:
            text = self.path.read_text(encoding='utf-8')
        except FileNotFoundError:
            return {}
        try:
            days: Days = {}
            for day, apps in json.loads(text)['days'].items():
                for app, t in apps.items():
                    _add(days, day, app, float(t['open']), float(t['active']))
            return days
        except (KeyError, TypeError, AttributeError) as e:
            raise ValueError(f"unexpected stats format: {e}") from e

    def _write(self, days: Days):
        """Replace the stats file in one step, so a crash can't leave half of it."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        rounded = {
            day: {app: {k: round(v, 2) for k, v in t.items()} for app, t in sorted(apps.items())}
            for day, apps in sorted(days.items())
        }
        temp_path = self.path.with_name(f"{self.path.name}.{os.getpid()}.tmp")
        temp_path.write_text(json.dumps({'version': 1, 'days': rounded}, indent=1, ensure_ascii=False),
                             encoding='utf-8')
        os.replace(temp_path, self.path)

    def _set_aside_damaged_file(self):
        """Keep a damaged stats file under another name instead of overwriting it."""
        backup = self.path.with_name(f"{self.path.stem}.damaged-{int(time.time())}.json")
        try:
            os.replace(self.path, backup)
            logger.warning(f"Stats file was damaged; kept it as {backup}")
        except OSError as e:
            logger.warning(f"Stats file is damaged and could not be moved: {e}")
