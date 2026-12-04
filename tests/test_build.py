"""Checks for the JPA Store release artifact."""

import json
import runpy
import zipfile
from argparse import ArgumentTypeError

import pytest

from build import JPA_BUNDLE_ID, create_jpa_package, parse_version, write_build_version


def test_build_version_flag(tmp_path):
    assert parse_version("v2.3.4") == "2.3.4"
    with pytest.raises(ArgumentTypeError):
        parse_version("invalid")
    version_module = tmp_path / "_build_version.py"
    write_build_version("2.3.4", version_module)
    assert runpy.run_path(str(version_module))["APP_VERSION"] == "2.3.4"


def test_jpa_contains_only_standalone_app(tmp_path):
    exe = tmp_path / "OnionAggregate.exe"
    icon = tmp_path / "icon.png"
    package = tmp_path / "OnionAggregate.jpa"
    exe.write_bytes(b"standalone app")
    icon.write_bytes(b"icon")

    create_jpa_package(exe, icon, package, "2.3.4")

    with zipfile.ZipFile(package) as archive:
        assert set(archive.namelist()) == {
            "manifest.json",
            "root/OnionAggregate.exe",
            "assets/icon.png",
        }
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["bundleId"] == JPA_BUNDLE_ID
        assert manifest["version"] == "2.3.4"
        assert manifest["entryPoint"] == "root/OnionAggregate.exe"
        assert manifest["shortcut"] == {
            "create": True,
            "target": "root/OnionAggregate.exe",
        }
        assert archive.read("root/OnionAggregate.exe") == exe.read_bytes()
