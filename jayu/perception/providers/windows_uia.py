from __future__ import annotations

import sys
from typing import Iterable

from jayu.errors import DependencyMissingError
from jayu.state.ax_state import AxElementState
from jayu.types import Rect

class WindowsUiaProvider:
    def __init__(self, *, backend: str = "uia") -> None:
        if sys.platform != "win32":
            raise RuntimeError("WindowsUiaProvider can only be used on Windows")
        self._backend = backend

        try:
            from pywinauto import Desktop  # type: ignore
        except Exception as e:
            raise DependencyMissingError(
                "pywinauto is required on Windows; install the 'windows' extra"
            ) from e

        self._Desktop = Desktop

    def iter_elements(self) -> Iterable[object]:
        desktop = self._Desktop(backend=self._backend)
        for w in desktop.windows():
            yield w
            try:
                for d in w.descendants():
                    yield d
            except Exception:
                continue

    def find_by_name(self, name: str) -> list[object]:
        name_key = name.casefold()
        matches: list[object] = []
        for el in self.iter_elements():
            try:
                el_name = getattr(el.element_info, "name", None)
            except Exception:
                el_name = None
            if not el_name:
                continue
            if el_name.casefold() == name_key:
                matches.append(el)
                continue
            if name_key in el_name.casefold():
                matches.append(el)
        return matches

    def get_bounds(self, el: object) -> Rect | None:
        try:
            r = el.rectangle()
            return Rect(left=float(r.left), top=float(r.top), right=float(r.right), bottom=float(r.bottom))
        except Exception:
            try:
                r = el.rectangle
                return Rect(
                    left=float(r.left),
                    top=float(r.top),
                    right=float(r.right),
                    bottom=float(r.bottom),
                )
            except Exception:
                return None

    def get_state(self, el: object) -> AxElementState:
        name = None
        role = None
        enabled = None
        visible = None
        focused = None
        selected = None
        value = None
        bounds = None
        active_title = None

        try:
            info = el.element_info
            name = getattr(info, "name", None)
            role = getattr(info, "control_type", None)
            enabled = bool(getattr(info, "enabled", False)) if hasattr(info, "enabled") else None
            visible = bool(getattr(info, "visible", False)) if hasattr(info, "visible") else None
        except Exception:
            pass

        try:
            focused = bool(getattr(el, "has_keyboard_focus", lambda: False)())
        except Exception:
            try:
                focused = bool(getattr(el.element_info, "has_keyboard_focus", False))
            except Exception:
                focused = None

        try:
            bounds = self.get_bounds(el)
        except Exception:
            bounds = None

        try:
            value_iface = getattr(el, "iface_value", None)
            if value_iface is not None:
                value = str(value_iface.CurrentValue)
        except Exception:
            value = None

        try:
            sel_iface = getattr(el, "iface_selection_item", None)
            if sel_iface is not None:
                selected = bool(sel_iface.CurrentIsSelected)
        except Exception:
            selected = None

        try:
            desktop = self._Desktop(backend=self._backend)
            active = desktop.active()
            if active is not None:
                active_title = str(active.window_text())
        except Exception:
            active_title = None

        return AxElementState(
            name=name,
            role=role,
            value=value,
            enabled=enabled,
            visible=visible,
            focused=focused,
            selected=selected,
            bounds=bounds,
            active_window_title=active_title,
        )

    def click(self, el: object) -> None:
        wrapper = el

        invoke = getattr(wrapper, "invoke", None)
        if callable(invoke):
            try:
                invoke()
                return
            except Exception:
                pass

        iface_invoke = getattr(wrapper, "iface_invoke", None)
        if iface_invoke is not None:
            try:
                iface_invoke.Invoke()
                return
            except Exception:
                pass

        click_input = getattr(wrapper, "click_input", None)
        if callable(click_input):
            click_input()
            return

        raise RuntimeError("Element is not clickable via UIA")
