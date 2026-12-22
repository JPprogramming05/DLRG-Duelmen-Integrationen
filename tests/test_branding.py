"""Verify shipped branding assets for light/dark and normal/retina frontends."""

import struct
from pathlib import Path

import pytest

BRAND = Path(__file__).parents[1] / "custom_components" / "samsungtv_mdc" / "brand"


@pytest.mark.parametrize("theme", ["", "dark_"])
@pytest.mark.parametrize("kind", ["icon", "logo"])
@pytest.mark.parametrize(("suffix", "size"), [("", 256), ("@2x", 512)])
def test_frontend_brand_image_is_packaged(theme, kind, suffix, size):
    data = (BRAND / f"{theme}{kind}{suffix}.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (size, size)
