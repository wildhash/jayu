from __future__ import annotations

import sys
from typing import Iterable

from jayu.errors import DependencyMissingError
from jayu.state.ax_state import AxElementState
from jayu.types import Rect


class MacosAxProvider:
    def __init__(self, *, bundle_id: str | None = None) -> None:
        if sys.platform != "darwin":
            raise RuntimeError("MacosAxProvider can only be used on macOS")

        try:
            import atomacos  # type: ignore
        except Exception as e:
            raise DependencyMissingError(
                "atomacos is required on macOS; install the 'macos' extra"
            ) from e

        self._atomacos = atomacos
        self._bundle_id = bundle_id

    def _app(self):
        if self._bundle_id:
            return self._atomacos.getAppRefByBundleId(self._bundle_id)
        return self._atomacos.getFrontmostApp()

    def iter_elements(self) -> Iterable[object]:
        app = self._app()
        yield app
        stack = [app]
        seen: set[int] = set()

        while stack:
            el = stack.pop()
            el_id = id(el)
            if el_id in seen:
                continue
            seen.add(el_id)

            try:
                children = list(getattr(el, "children", lambda: [])())
            except Exception:
                children = []
            for ch in children:
                yield ch
                stack.append(ch)

    def find_by_name(self, name: str) -> list[object]:
        app = self._app()
        matches: list[object] = []

        def _try(attr: str) -> None:
            try:
                found = app.findAllR(**{attr: name})
                matches.extend(found)
            except Exception:
                return

        _try("AXTitle")
        _try("AXDescription")
        _try("AXIdentifier")

        if matches:
            return matches

        name_key = name.casefold()
        for el in self.iter_elements():
            el_name = self._element_name(el)
            if not el_name:
                continue
            if el_name.casefold() == name_key or name_key in el_name.casefold():
                matches.append(el)
        return matches

    def _element_name(self, el: object) -> str | None:
        for attr in ("AXTitle", "AXDescription", "AXIdentifier"):
            try:
                v = getattr(el, attr)
                if v is not None:
                    return str(v)
            except Exception:
                continue
        return None

    def get_bounds(self, el: object) -> Rect | None:
        try:
            pos = getattr(el, "AXPosition")
            size = getattr(el, "AXSize")
            x = float(pos[0])
            y = float(pos[1])
            w = float(size[0])
            h = float(size[1])
            return Rect(left=x, top=y, right=x + w, bottom=y + h)
        except Exception:
            return None

    def get_state(self, el: object) -> AxElementState:
        name = self._element_name(el)
        role = None
        enabled = None
        visible = None
        focused = None
        selected = None
        value = None
        bounds = self.get_bounds(el)

        try:
            role = str(getattr(el, "AXRole"))
        except Exception:
            role = None

        try:
            enabled = bool(getattr(el, "AXEnabled"))
        except Exception:
            enabled = None

        try:
            visible = bool(getattr(el, "AXVisible"))
        except Exception:
            visible = None

        try:
            focused = bool(getattr(el, "AXFocused"))
        except Exception:
            focused = None

        try:
            selected = bool(getattr(el, "AXSelected"))
        except Exception:
            selected = None

        try:
            v = getattr(el, "AXValue")
            if v is not None:
                value = str(v)
        except Exception:
            value = None

        active_title = None
        try:
            app = self._app()
            try:
                active_title = str(app.AXTitle)
            except Exception:
                active_title = None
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
        press = getattr(el, "Press", None)
        if callable(press):
            press()
            return

        try:
            el.performAction("AXPress")
            return
        except Exception:
            pass

        raise RuntimeError("Element is not clickable via AX")
