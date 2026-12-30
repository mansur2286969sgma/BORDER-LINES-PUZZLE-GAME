"""Browser build (pygbag / WebAssembly): storage and clipboard."""

import sys
from typing import Any, Optional

IS_WEB: bool = sys.platform == "emscripten"
_SAVE_KEY = "border_lines_progress_v2"


def _window() -> Any:
    import platform

    return platform.window  # type: ignore[attr-defined]  # added by pygbag


def load_save() -> Optional[str]:
    """Read the save from the browser. It may be blocked (private mode), then there is no save."""
    try:
        raw = _window().localStorage.getItem(_SAVE_KEY)
        return str(raw) if raw else None
    except Exception:  # the JS bridge raises its own error types
        return None


def store_save(text: str) -> None:
    """Keep the save in the browser, so progress survives closing the tab."""
    try:
        _window().localStorage.setItem(_SAVE_KEY, text)
    except Exception:
        pass


def copy_text(text: str) -> bool:
    """Put text on the clipboard. True if it worked."""
    try:
        if IS_WEB:
            return bool(_window().copy_text(text))
        import pygame

        if not pygame.scrap.get_init():
            pygame.scrap.init()
        pygame.scrap.put_text(text)  # type: ignore[attr-defined]  # pygame-ce only
        return True
    except Exception:  # no clipboard, or it is blocked
        return False
