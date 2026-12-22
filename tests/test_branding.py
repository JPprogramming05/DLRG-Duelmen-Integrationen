"""Verify shipped logos, names and the retained original Flip artwork."""

import hashlib
import json
import re
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "samsungtv_mdc"
BRAND = INTEGRATION / "brand"


@pytest.mark.parametrize("theme", ["", "dark_"])
@pytest.mark.parametrize("kind", ["icon", "logo"])
@pytest.mark.parametrize(("suffix", "size"), [("", 256), ("@2x", 512)])
def test_frontend_brand_image_is_packaged(theme, kind, suffix, size):
    data = (BRAND / f"{theme}{kind}{suffix}.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    assert width == size
    if kind == "icon":
        assert height == size
    else:
        # Preserve the supplied 1200:133 banner aspect ratio, allowing rounding.
        assert abs(height - size * 133 / 1200) <= 1


def test_repository_name_and_device_integration_name_are_distinct():
    assert json.loads((ROOT / "hacs.json").read_text())["name"] == "DLRG Dülmen Integrationen"
    manifest = json.loads((INTEGRATION / "manifest.json").read_text())
    assert manifest["name"] == "DLRG Dülmen Integration"
    assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"])
    assert (ROOT / "CHANGELOG.md").read_text().startswith(f"# {manifest['version']}\n")
    assert f"## Version {manifest['version']}" in (ROOT / "README.md").read_text()
    assert manifest["domain"] == "samsungtv_mdc"
    for lang in ("en", "de"):
        data = json.loads((INTEGRATION / "translations" / f"{lang}.json").read_text())
        assert data["title"] == "DLRG Dülmen Integration"
        assert data["config"]["step"]["display"]["title"] == "Samsung Flip"


@pytest.mark.parametrize(
    ("name", "original_sha"),
    [
        ("samsung-flip-icon.png", "60df4be5e8a4013ba33472d81331683b6448136d"),
        ("samsung-flip-icon@2x.png", "e598fa0df8c38728f75fbb133dc87fbd17eb76fb"),
    ],
)
def test_original_flip_artwork_is_preserved(name, original_sha):
    data = (INTEGRATION / "assets" / name).read_bytes()
    assert (
        hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == original_sha
    )


def test_readme_uses_the_scaled_dlrg_banner():
    readme = (ROOT / "README.md").read_text()
    assert (
        'src="custom_components/samsungtv_mdc/assets/dlrg-duelmen-logo.png" width="600"' in readme
    )
    data = (INTEGRATION / "assets" / "dlrg-duelmen-logo.png").read_bytes()
    assert struct.unpack(">II", data[16:24]) == (600, 67)
