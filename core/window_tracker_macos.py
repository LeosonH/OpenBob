"""macOS-specific window tracking implementation."""
import os
import sys
import logging
from typing import List, Optional

from core.window_tracker_base import WindowTrackerBase
from core.data_models import WindowInfo

try:
    from Quartz import (
        CGWindowListCopyWindowInfo,
        kCGWindowListOptionOnScreenOnly,
        kCGWindowListExcludeDesktopElements,
        kCGNullWindowID
    )
    from AppKit import NSWorkspace, NSRunningApplication, NSApplicationActivateAllWindows
    MACOS_AVAILABLE = True
except ImportError:
    MACOS_AVAILABLE = False

try:
    # macOS 10.15+: other apps' window titles are only visible with
    # Screen Recording permission.
    from Quartz import CGPreflightScreenCaptureAccess
except ImportError:
    CGPreflightScreenCaptureAccess = None

from config import MIN_TITLE_LENGTH

logger = logging.getLogger(__name__)


class MacOSWindowTracker(WindowTrackerBase):
    """macOS-specific window tracking using Quartz and AppKit."""

    def __init__(self):
        """Initialize macOS window tracker."""
        self._workspace = None
        self._has_title_access = True
        if MACOS_AVAILABLE:
            self._workspace = NSWorkspace.sharedWorkspace()
            self._has_title_access = self._check_title_access()

    def _check_title_access(self) -> bool:
        """Check for Screen Recording permission without prompting for it.

        Without it macOS hides other apps' window titles, so windows are
        labelled with their app name instead.
        """
        if CGPreflightScreenCaptureAccess is None:
            return True
        try:
            if CGPreflightScreenCaptureAccess():
                return True
        except Exception as e:
            logger.debug(f"Error checking Screen Recording permission: {e}")
            return True
        logger.warning(
            "Screen Recording permission is not granted, so other apps' window "
            "titles are hidden; showing app names instead. To see titles, allow "
            "the app that runs Python (e.g. Terminal) in System Settings > "
            "Privacy & Security > Screen Recording, then restart it."
        )
        return False

    def is_supported(self) -> bool:
        """Check if macOS platform is available."""
        return sys.platform == 'darwin' and MACOS_AVAILABLE

    def enumerate_windows(self) -> List[WindowInfo]:
        """Enumerate all valid windows on macOS.

        Returns:
            List of WindowInfo objects
        """
        if not MACOS_AVAILABLE:
            logger.error("Quartz/AppKit not available. Install pyobjc-framework-Quartz and pyobjc-framework-Cocoa.")
            return []

        windows = []
        windows_by_pid = {}
        own_pid = os.getpid()
        active_app_name = self._get_active_app_name()

        try:
            # Get all on-screen windows
            window_list = CGWindowListCopyWindowInfo(
                kCGWindowListOptionOnScreenOnly | kCGWindowListExcludeDesktopElements,
                kCGNullWindowID
            )

            for window in window_list:
                # Filter system windows (only show layer 0 = normal windows)
                layer = window.get('kCGWindowLayer', 0)
                if layer != 0:
                    continue

                # Get window info
                title = window.get('kCGWindowName', '')
                owner = window.get('kCGWindowOwnerName', '')
                window_id = window.get('kCGWindowNumber', 0)
                owner_pid = window.get('kCGWindowOwnerPID', 0)

                # Skip the tracker's own window
                if owner_pid == own_pid:
                    continue

                # Without Screen Recording permission macOS hides other apps'
                # titles, so fall back to the app name.
                if not title and not self._has_title_access:
                    title = owner

                # Skip windows without titles or from system processes
                if not title or len(title) < MIN_TITLE_LENGTH:
                    continue

                # Skip certain system applications
                if self._should_exclude_app(owner):
                    continue

                # Check if this window belongs to the active application
                is_active = (owner == active_app_name)

                # Without titles an app's windows look identical, so show
                # one persona per app, keyed by its process ID.
                if not self._has_title_access:
                    if owner_pid in windows_by_pid:
                        windows_by_pid[owner_pid].window_count += 1
                        continue
                    window_id = owner_pid

                window_info = WindowInfo(
                    hwnd=window_id,
                    title=title,
                    process_name=owner,
                    is_active=is_active,
                    is_visible=True,
                    pid=owner_pid
                )
                windows.append(window_info)
                if not self._has_title_access:
                    windows_by_pid[owner_pid] = window_info

        except Exception as e:
            logger.error(f"Error enumerating windows on macOS: {e}")

        return windows

    def activate_window(self, window) -> bool:
        """Bring the window's app to the front (macOS activates whole apps)."""
        if not MACOS_AVAILABLE or not window.pid:
            return False
        try:
            app = NSRunningApplication.runningApplicationWithProcessIdentifier_(window.pid)
            if app is None:
                return False
            return bool(app.activateWithOptions_(NSApplicationActivateAllWindows))
        except Exception as e:
            logger.warning(f"Could not activate {window.process_name}: {e}")
            return False

    def get_active_window_handle(self) -> Optional[int]:
        """Get the currently active window handle.

        Note: On macOS, we can only reliably get the active application,
        not the specific window. Returns a synthetic ID based on app name.

        Returns:
            Synthetic window ID or None
        """
        if not MACOS_AVAILABLE:
            return None

        try:
            active_app = self._workspace.activeApplication()
            app_name = active_app.get('NSApplicationName', '')
            # Return hash of app name as synthetic window ID
            return hash(app_name) if app_name else None
        except Exception as e:
            logger.debug(f"Error getting active window: {e}")
            return None

    def _get_active_app_name(self) -> str:
        """Get the name of the currently active application.

        Returns:
            Active application name
        """
        try:
            active_app = self._workspace.activeApplication()
            return active_app.get('NSApplicationName', '')
        except Exception as e:
            logger.debug(f"Error getting active app: {e}")
            return ""

    def _should_exclude_app(self, app_name: str) -> bool:
        """Check if an application should be excluded from tracking.

        Args:
            app_name: Application name

        Returns:
            True if app should be excluded
        """
        # Exclude common system applications
        excluded_apps = {
            'Dock',
            'Spotlight',
            'SystemUIServer',
            'ControlCenter',
            'NotificationCenter',
            'WindowServer',
            'loginwindow',
            'Finder',  # Optional - you may want to track Finder windows
        }

        return app_name in excluded_apps
