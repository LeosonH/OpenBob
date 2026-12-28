"""Abstract base class for platform-specific window tracking."""
from abc import ABC, abstractmethod
from typing import List, Optional
from core.data_models import WindowInfo


class WindowTrackerBase(ABC):
    """Abstract base class for window tracking across platforms."""

    @abstractmethod
    def enumerate_windows(self) -> List[WindowInfo]:
        """Enumerate all visible windows.

        Returns:
            List of WindowInfo objects for all visible windows
        """
        pass

    @abstractmethod
    def get_active_window_handle(self):
        """Get the handle/ID of the currently active window.

        Returns:
            Window handle/ID (type varies by platform)
        """
        pass

    def activate_window(self, window, force: bool = False) -> bool:
        """Ask the system to bring a window's app to the front.

        Args:
            window: WindowInfo of the window to activate
            force: Use a stronger method, for when a first request had no effect

        Returns:
            True if the request was made, False if unsupported or it failed.
            The system may still ignore it: check with is_frontmost().
        """
        return False

    def is_frontmost(self, window) -> Optional[bool]:
        """Check whether a window's app is in front (None if unknown)."""
        return None

    def seconds_since_input(self) -> float:
        """Seconds since the last keyboard or mouse input (0 if unknown)."""
        return 0.0

    @abstractmethod
    def is_supported(self) -> bool:
        """Check if this platform is supported.

        Returns:
            True if the current platform is supported by this implementation
        """
        pass
