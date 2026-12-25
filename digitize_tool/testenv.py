"""Shared test helpers for environment-dependent tests.

The master fonts are private and cannot be published, so CI does not have
them. Tests that render pages need those fonts and skip with a stated reason
when they are missing. They run in full wherever DIGITIZE_FONTS is set.
"""

import os
import unittest

from .render import fonts


def font_reason():
    """Return why the private fonts are unavailable, or None when present."""
    try:
        fonts(os.getenv("DIGITIZE_FONTS", ""))
    except (ValueError, OSError) as error:
        return "private fonts unavailable (set DIGITIZE_FONTS): " + str(error)
    return None


FONT_REASON = font_reason()

needs_fonts = unittest.skipIf(FONT_REASON is not None, FONT_REASON or "")
