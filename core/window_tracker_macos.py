"""macOS-specific window tracking implementation."""
import os
import sys
import logging
from dataclasses import replace
from typing import List, Optional

from core.window_tracker_base import WindowTrackerBase
from core.data_models import WindowInfo

try:
    from Quartz import (
        CGWindowListCopyWindowInfo,
        CGEventSourceSecondsSinceLastEventType,
        kCGAnyInputEventType,
        kCGEventSourceStateCombinedSessionState,
        kCGWindowListOptionAll,
        kCGWindowListExcludeDesktopElements,
        kCGNullWindowID
    )
    from AppKit import (
        NSApplicationActivateAllWindows,
        NSApplicationActivationPolicyRegular,
        NSRunningApplication,
        NSWorkspace,
        NSWorkspaceOpenConfiguration
    )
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
        self._last_shown = {}  # pid -> WindowInfos last seen on screen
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
        """Enumerate windows of all running apps on macOS.

        Apps whose windows are all hidden (minimized, closed, or on another
        Space) are still listed, with on_screen=False, until they quit.

        Returns:
            List of WindowInfo objects
        """
        if not MACOS_AVAILABLE:
            logger.error("Quartz/AppKit not available. Install pyobjc-framework-Quartz and pyobjc-framework-Cocoa.")
            return []

        try:
            window_list = CGWindowListCopyWindowInfo(
                kCGWindowListOptionAll | kCGWindowListExcludeDesktopElements,
                kCGNullWindowID
            )
            return self._collect_windows(window_list)
        except Exception as e:
            logger.error(f"Error enumerating windows on macOS: {e}")
            return []

    def _collect_windows(self, window_list) -> List[WindowInfo]:
        """Turn the system's window list into tracked windows."""
        own_pid = os.getpid()
        active_app_name = self._get_active_app_name()
        shown = {}  # pid -> WindowInfos on screen
        owners = {}  # pid -> app name, for every app with any window
        existing_ids = set()

        for window in window_list:
            # Filter system windows (only layer 0 = normal windows)
            if window.get('kCGWindowLayer', 0) != 0:
                continue

            owner = window.get('kCGWindowOwnerName', '')
            pid = window.get('kCGWindowOwnerPID', 0)

            # Skip the tracker's own window and certain system applications
            if pid == own_pid or not owner or self._should_exclude_app(owner):
                continue

            window_id = window.get('kCGWindowNumber', 0)
            owners[pid] = owner
            existing_ids.add(window_id)
            if not window.get('kCGWindowIsOnscreen', False):
                continue

            title = window.get('kCGWindowName', '')
            if not self._has_title_access:
                # Titles are hidden, so an app's windows look identical: show
                # one persona per app, keyed by its process ID.
                if pid in shown:
                    shown[pid][0].window_count += 1
                    continue
                title = title or owner
                window_id = pid

            if not title or len(title) < MIN_TITLE_LENGTH:
                continue

            shown.setdefault(pid, []).append(WindowInfo(
                hwnd=window_id,
                title=title,
                process_name=owner,
                is_active=(owner == active_app_name),
                pid=pid
            ))

        windows = []
        shown_names = {owners[pid] for pid in shown}
        for pid, owner in owners.items():
            if pid in shown:
                self._last_shown[pid] = shown[pid]
                windows.extend(shown[pid])
            elif f"{owner} Helper" in shown_names:
                continue  # Its windows belong to a helper process (e.g. Steam)
            elif self._is_regular_app(pid):
                windows.extend(self._hidden_windows(pid, owner, existing_ids, owner == active_app_name))

        # Forget apps that quit
        for pid in list(self._last_shown):
            if pid not in owners:
                del self._last_shown[pid]

        return windows

    def _hidden_windows(self, pid, owner, existing_ids, is_active) -> List[WindowInfo]:
        """List an app that is running without a window on screen.

        Reuses the entries it had while visible, so its personas stay the same.
        """
        entries = [
            replace(w, is_active=is_active, on_screen=False)
            for w in self._last_shown.get(pid, [])
            if not self._has_title_access or w.hwnd in existing_ids
        ]
        if entries:
            return entries
        # With titles, IDs are window numbers, so use a negative ID to avoid clashes
        return [WindowInfo(
            hwnd=-pid if self._has_title_access else pid,
            title=owner,
            process_name=owner,
            is_active=is_active,
            pid=pid,
            on_screen=False
        )]

    def _is_regular_app(self, pid) -> bool:
        """Check that a process is a normal Dock app, not a background helper."""
        app = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
        return app is not None and app.activationPolicy() == NSApplicationActivationPolicyRegular

    def activate_window(self, window, force: bool = False) -> bool:
        """Ask macOS to bring the window's app to the front.

        macOS refuses plain activation unless OpenBob is the active app, so
        the fallback is to open the app the way a Dock click would. That also
        brings back minimized windows, so it's used first for hidden apps.
        """
        if not MACOS_AVAILABLE or not window.pid:
            return False
        try:
            app = NSRunningApplication.runningApplicationWithProcessIdentifier_(window.pid)
            if app is None:
                return False
            if window.on_screen and not force:
                if app.activateWithOptions_(NSApplicationActivateAllWindows):
                    return True
            if app.bundleURL() is None:
                return bool(app.activateWithOptions_(NSApplicationActivateAllWindows))
            config = NSWorkspaceOpenConfiguration.configuration()
            config.setActivates_(True)
            self._workspace.openApplicationAtURL_configuration_completionHandler_(
                app.bundleURL(), config, None)
            return True
        except Exception as e:
            logger.warning(f"Could not activate {window.process_name}: {e}")
            return False

    def is_frontmost(self, window) -> Optional[bool]:
        """Check whether the window's app is the frontmost app."""
        try:
            front = self._workspace.frontmostApplication()
            return front is not None and front.processIdentifier() == window.pid
        except Exception as e:
            logger.debug(f"Error checking frontmost app: {e}")
            return None

    def seconds_since_input(self) -> float:
        """Seconds since the last keyboard or mouse input."""
        try:
            return CGEventSourceSecondsSinceLastEventType(
                kCGEventSourceStateCombinedSessionState, kCGAnyInputEventType)
        except Exception as e:
            logger.debug(f"Error reading input idle time: {e}")
            return 0.0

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
