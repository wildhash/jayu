from __future__ import annotations

from dataclasses import dataclass

from jayu.types import Rect


@dataclass(frozen=True)
class AxElementState:
    """A comparable snapshot of a single Accessibility element."""

    name: str | None
    role: str | None
    value: str | None
    enabled: bool | None
    visible: bool | None
    focused: bool | None
    selected: bool | None
    bounds: Rect | None
    active_window_title: str | None

    def fingerprint(self) -> tuple[object, ...]:
        bounds = None
        if self.bounds is not None:
            bounds = (self.bounds.left, self.bounds.top, self.bounds.right, self.bounds.bottom)
        return (
            self.name,
            self.role,
            self.value,
            self.enabled,
            self.visible,
            self.focused,
            self.selected,
            bounds,
            self.active_window_title,
        )
