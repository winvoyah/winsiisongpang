"""One strategy per regime. Each file starts with its rules in plain English."""

from . import calm, free_fall, nervous, ranging

BY_REGIME = {
    "CALM": calm,
    "RANGING": ranging,
    "NERVOUS": nervous,
    "FREE_FALL": free_fall,
}
