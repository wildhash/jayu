from __future__ import annotations

import sys
from dataclasses import dataclass

from jayu.errors import DependencyMissingError, ElementNotFoundError, UnsupportedPlatformError
from jayu.state.ax_state import AxElementState
from jayu.types import Point


@dataclass(frozen=True)
class CoordinateTransformer:
    """Converts between logical coordinates (points/DIPs) and physical pixels."""

    logical_to_physical_scale: float

    @staticmethod
    def from_system() -> "CoordinateTransformer":
        if sys.platform == "win32":
            return CoordinateTransformer._from_windows_system_dpi()
        if sys.platform == "darwin":
            return CoordinateTransformer._from_macos_backing_scale_factor()
        raise UnsupportedPlatformError(f"Unsupported platform: {sys.platform}")

    def to_physical(self, point: Point) -> Point:
        x, y = point
        s = self.logical_to_physical_scale
        return (x * s, y * s)

    def to_logical(self, point: Point) -> Point:
        x, y = point
        s = self.logical_to_physical_scale
        return (x / s, y / s)

    @staticmethod
    def _from_windows_system_dpi() -> "CoordinateTransformer":
        try:
            import ctypes
        except Exception as e:  # pragma: no cover
            raise DependencyMissingError("ctypes is required on Windows") from e

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        try:
            get_dpi_for_system = user32.GetDpiForSystem
        except AttributeError:
            get_dpi_for_system = None

        dpi = 96
        if get_dpi_for_system is not None:
            get_dpi_for_system.restype = ctypes.c_uint
            dpi = int(get_dpi_for_system())
        else:
            gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
            hdc = user32.GetDC(None)
            if hdc:
                try:
                    LOGPIXELSX = 88
                    dpi = int(gdi32.GetDeviceCaps(hdc, LOGPIXELSX))
                finally:
                    user32.ReleaseDC(None, hdc)

        return CoordinateTransformer(logical_to_physical_scale=float(dpi) / 96.0)

    @staticmethod
    def _from_macos_backing_scale_factor() -> "CoordinateTransformer":
        try:
            from AppKit import NSScreen  # type: ignore
        except Exception as e:
            raise DependencyMissingError(
                "pyobjc is required on macOS for DPI scaling; install the 'macos' extra"
            ) from e

        main = NSScreen.mainScreen()
        scale = 1.0
        if main is not None:
            scale = float(main.backingScaleFactor())
        return CoordinateTransformer(logical_to_physical_scale=scale)


class VisionFusion:
    """Perception layer backed by OS Accessibility APIs (UIA on Windows, AX on macOS)."""

    def __init__(
        self,
        *,
        coordinate_transformer: CoordinateTransformer | None = None,
        macos_bundle_id: str | None = None,
        windows_backend: str = "uia",
    ) -> None:
        self._coordinate_transformer = coordinate_transformer or CoordinateTransformer.from_system()
        self._macos_bundle_id = macos_bundle_id
        self._windows_backend = windows_backend

        if sys.platform == "win32":
            from jayu.perception.providers.windows_uia import WindowsUiaProvider

            self._provider = WindowsUiaProvider(backend=windows_backend)
        elif sys.platform == "darwin":
            from jayu.perception.providers.macos_ax import MacosAxProvider

            self._provider = MacosAxProvider(bundle_id=macos_bundle_id)
        else:
            raise UnsupportedPlatformError(f"Unsupported platform: {sys.platform}")

    @property
    def coordinate_transformer(self) -> CoordinateTransformer:
        return self._coordinate_transformer

    def get_accessibility_tree_snapshot(self, *, max_nodes: int = 5000) -> list[dict[str, object]]:
        """Returns a lightweight snapshot of the current AX tree.

        This is intended for debugging and agent prompting (not for clicking).
        """

        snapshot: list[dict[str, object]] = []
        for idx, el in enumerate(self._provider.iter_elements()):
            if idx >= max_nodes:
                break
            state = self._provider.get_state(el)
            snapshot.append(
                {
                    "name": state.name,
                    "role": state.role,
                    "enabled": state.enabled,
                    "visible": state.visible,
                    "focused": state.focused,
                    "selected": state.selected,
                    "bounds": None
                    if state.bounds is None
                    else {
                        "left": state.bounds.left,
                        "top": state.bounds.top,
                        "right": state.bounds.right,
                        "bottom": state.bounds.bottom,
                    },
                }
            )
        return snapshot

    def get_element_center(self, element_name: str, *, space: str = "physical") -> Point:
        """Find an element by name in the AX tree and return its center point.

        Args:
          element_name: Accessibility name/title/label.
          space: "physical" (pixels) or "logical" (points/DIPs).
        """

        element = self._find_best_match(element_name)
        bounds = self._provider.get_bounds(element)
        if bounds is None:
            raise ElementNotFoundError(f"Element '{element_name}' has no bounds")

        center = bounds.center
        if sys.platform == "darwin":
            # Accessibility coordinates are typically in logical points on macOS.
            if space == "logical":
                return center
            if space == "physical":
                return self.coordinate_transformer.to_physical(center)
        else:
            # UIA coordinates are typically in physical pixels on Windows.
            if space == "physical":
                return center
            if space == "logical":
                return self.coordinate_transformer.to_logical(center)

        raise ValueError("space must be 'physical' or 'logical'")

    def get_ax_state(self, element_name: str) -> AxElementState:
        element = self._find_best_match(element_name)
        return self._provider.get_state(element)

    def click(self, element_name: str) -> None:
        element = self._find_best_match(element_name)
        self._provider.click(element)

    def _find_best_match(self, element_name: str):
        matches = self._provider.find_by_name(element_name)
        if not matches:
            raise ElementNotFoundError(f"Element '{element_name}' not found")

        key = element_name.casefold()
        for el in matches:
            state = self._provider.get_state(el)
            if state.name is not None and state.name.casefold() == key:
                return el

        return matches[0]
