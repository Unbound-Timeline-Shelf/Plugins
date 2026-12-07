"""Pin what the SDK modules' ``API_CONTRACT_VERSION`` stamps mean and how they relate.

``sdk/plugin_protocol.py`` (1.1.11) and ``sdk/public_apps.py`` (1.1.12) deliberately differ. Each
stamp is the Plugin API revision its own module last changed for, like the ``x-api-contract-version``
on every exported schema; it is not "the current contract". Nothing at runtime reads either one. The
current contract is the host's ``PLUGIN_API_CONTRACT_VERSION``, mirrored by the newest stamp on the
schema snapshots in ``tools/schemas``, and plugins declare the contract they need in their manifests.
See "Contract version stamps" in wiki/docs/development/v1.1-migration.md.

Both files are bundled byte for byte into signed packages (``plugin_protocol.py`` into every
package), so editing either, even a comment, makes the next publish release new versions. That is why
the stamps are pinned here instead of being bumped to follow the host.
"""

import importlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]

# Revision each module last changed for. Change one only together with the module's behaviour, the
# note in v1.1-migration.md and the republish of every package that bundles the file.
SDK_STAMPS = {"sdk.plugin_protocol": "1.1.11", "sdk.public_apps": "1.1.12"}


def version(text):
    major, minor, patch = (int(part) for part in text.split("."))
    return major, minor, patch


def repository_contract():
    """The newest contract revision the repository's own schema snapshots are stamped with."""
    stamps = []
    for path in (ROOT / "tools/schemas").glob("*.json"):
        stamp = json.loads(path.read_text(encoding="utf-8")).get("x-api-contract-version")
        if stamp:
            stamps.append(version(stamp))
    return max(stamps)


@pytest.mark.parametrize(("module", "expected"), sorted(SDK_STAMPS.items()))
def test_sdk_module_stamp_is_the_documented_revision(module, expected):
    assert importlib.import_module(module).API_CONTRACT_VERSION == expected, (
        f"{module}.API_CONTRACT_VERSION changed. Update SDK_STAMPS, the note in "
        "wiki/docs/development/v1.1-migration.md and republish every package that bundles the file."
    )


@pytest.mark.parametrize("module", sorted(SDK_STAMPS))
def test_sdk_stamp_is_on_the_1_1_line_and_not_ahead_of_the_repository_contract(module):
    """The template sync requires the 1.1 line; a stamp past the snapshots would claim an unshipped API."""
    stamp = version(importlib.import_module(module).API_CONTRACT_VERSION)
    assert stamp[:2] == (1, 1)
    assert stamp <= repository_contract()


def test_every_sdk_module_with_a_stamp_is_pinned():
    stamped = {
        f"sdk.{path.stem}"
        for path in (ROOT / "sdk").glob("*.py")
        if "API_CONTRACT_VERSION" in path.read_text(encoding="utf-8")
    }
    assert stamped == set(SDK_STAMPS)


def test_public_app_plugins_declare_at_least_the_public_apps_revision():
    """The host refuses public-app capabilities below 1.1.12, the revision sdk/public_apps.py is stamped with."""
    floor = version(SDK_STAMPS["sdk.public_apps"])
    manifests = [
        path
        for pattern in ("official/*/manifest.json", "examples/*/manifest.json")
        for path in ROOT.glob(pattern)
        if "public_app" in json.loads(path.read_text(encoding="utf-8"))
    ]
    assert manifests, "expected at least one public-app plugin (Game Night)"
    for path in manifests:
        declared = json.loads(path.read_text(encoding="utf-8"))["api_contract_version"]
        assert version(declared) >= floor, f"{path.relative_to(ROOT)} declares {declared}"
