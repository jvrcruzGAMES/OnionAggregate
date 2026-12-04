"""Unit tests for OnionAggregate core, parsers, privacy guards, Tor port selection, and installer."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from onion_aggregate.core.config import find_free_tor_port
from onion_aggregate.core.parser import (
    RawResult,
    is_onion,
    looks_like_captcha,
    parse_engine_html,
    unwrap_redirect,
)
from onion_aggregate.core.search_engine import (
    TorSearchClient,
    aggregate_and_rank,
    load_engines,
)
from onion_aggregate.core.tor_manager import TorManager, detect_tor_platform
from onion_aggregate.installer.installer_core import (
    MAIN_EXE_NAME,
    RemoteRelease,
    get_installed_info,
    install_or_update,
    is_newer_version,
    select_release_asset,
    uninstall_app,
)


def test_load_all_13_ghost_engines() -> None:
    engines = load_engines()
    ids = {e["id"] for e in engines}
    expected = {
        "ahmia",
        "torch",
        "tordex",
        "tor66",
        "onionland",
        "excavator",
        "amnesia",
        "deepsearches",
        "torland",
        "onionway",
        "oss",
        "notevil",
        "torgle",
    }
    assert ids == expected


def test_non_default_tor_port() -> None:
    port = find_free_tor_port()
    assert port not in (9050, 9051, 9150, 9151)
    assert 1024 <= port <= 65535


def test_onion_only_egress_guard() -> None:
    TorSearchClient._assert_onion_url(
        "http://juhanurmihxlp77nkq76byazcldy2hlmovfu2epvl5ankdibsot4csyd.onion/search/?q=test"
    )
    with pytest.raises(ValueError):
        TorSearchClient._assert_onion_url("https://example.com/search?q=test")
    with pytest.raises(ValueError):
        TorSearchClient._assert_onion_url("ftp://somehost.onion/file")


def test_unwrap_redirect_and_is_onion() -> None:
    wrapped = "http://engine.onion/redirect?url=http%3A%2F%2Ftarget234567abcdef.onion%2Fpage"
    assert unwrap_redirect(wrapped) == "http://target234567abcdef.onion/page"
    assert is_onion("http://target234567abcdef.onion/page")
    assert not is_onion("https://clearnet.example.org/")


def test_looks_like_captcha() -> None:
    assert looks_like_captcha(
        '<form action="/verify" class="captcha-form">Verify you are human</form>'
    )
    assert not looks_like_captcha(
        "<html><body><p>Normal search results page</p></body></html>"
    )


def test_selector_parser_ahmia_sample() -> None:
    engines = {e["id"]: e for e in load_engines()}
    html = """
    <ol class="searchResults">
      <li class="result">
        <h4><a href="http://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.onion/docs">Privacy Docs</a></h4>
        <p>Comprehensive guide to privacy tools.</p>
      </li>
    </ol>
    """
    results = parse_engine_html(engines["ahmia"], html)
    assert len(results) == 1
    assert results[0].title == "Privacy Docs"
    assert results[0].url.endswith(".onion/docs")
    assert "privacy tools" in results[0].snippet


def test_custom_parser_notevil_sample() -> None:
    engines = {e["id"]: e for e in load_engines()}
    html = """
    <div class="result-item">
      <a class="result-title" href="#">Onion Wiki</a>
      <span class="result-url">http://bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.onion/wiki</span>
      <p class="result-desc">Community wiki index.</p>
    </div>
    """
    results = parse_engine_html(engines["notevil"], html)
    assert len(results) == 1
    assert results[0].title == "Onion Wiki"
    assert results[0].snippet == "Community wiki index."


def test_aggregate_dedup_and_bm25_ranking() -> None:
    raw = [
        (
            RawResult(
                engine_id="ahmia",
                title="Whonix OS",
                url="http://whonixaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.onion/",
                snippet="Anonymous operating system routed over Tor.",
            ),
            3.0,
        ),
        (
            RawResult(
                engine_id="torch",
                title="Whonix OS",
                url="http://whonixaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.onion",
                snippet="",
            ),
            2.0,
        ),
        (
            RawResult(
                engine_id="tordex",
                title="Unrelated Page",
                url="http://otherbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb.onion/",
                snippet="Nothing relevant here.",
            ),
            2.0,
        ),
    ]
    ranked = aggregate_and_rank("whonix tor", raw)
    assert len(ranked) == 2
    assert ranked[0].title == "Whonix OS"
    assert set(ranked[0].engines) == {"ahmia", "torch"}
    assert ranked[0].final_score > ranked[1].final_score


def test_detect_tor_platform() -> None:
    tag, exe = detect_tor_platform()
    assert tag in {
        "windows-x86_64",
        "windows-i686",
        "linux-x86_64",
        "linux-i686",
        "linux-aarch64",
        "macos-x86_64",
        "macos-aarch64",
    }
    assert exe in ("tor.exe", "tor")


def test_tor_manager_no_searches_on_disk(tmp_path: Path) -> None:
    tm = TorManager(runtime_dir=tmp_path / "tor-rt")
    assert not tm.is_tor_installed()
    assert not tm.is_running()
    tm.stop()


def test_installer_install_update_uninstall_roundtrip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_payload = tmp_path / "payload_src" / MAIN_EXE_NAME
    fake_payload.parent.mkdir(parents=True)
    fake_payload.write_bytes(b"FAKE_EXE_DATA")

    monkeypatch.setattr(
        "onion_aggregate.installer.installer_core.get_payload_executable",
        lambda: fake_payload,
    )
    monkeypatch.setattr(
        "onion_aggregate.installer.installer_core._register_windows_uninstaller",
        lambda *_args: None,
    )
    monkeypatch.setattr(
        "onion_aggregate.installer.installer_core._unregister_windows_uninstaller",
        lambda: None,
    )

    install_dir = tmp_path / "app_install"
    assert get_installed_info(install_dir) is None

    exe_path = install_or_update(
        install_dir=install_dir,
        desktop_shortcut=False,
        start_menu_shortcut=False,
    )
    assert exe_path.is_file()
    assert (install_dir / "version.json").is_file()

    info = get_installed_info(install_dir)
    assert info is not None
    meta = json.loads((install_dir / "version.json").read_text(encoding="utf-8"))
    assert meta["version"] == info.version

    uninstall_app(install_dir=install_dir, remove_tor_runtime=False)
    assert not install_dir.exists()


def test_github_release_version_and_asset_selection() -> None:
    assert is_newer_version("1.2.0", "1.0.0")
    assert not is_newer_version("1.0.0", "1.0.0")
    rel = RemoteRelease(
        version="1.2.0",
        tag_name="v1.2.0",
        html_url="https://github.com/jvrcruzGAMES/OnionAggregate/releases/tag/v1.2.0",
        assets=[
            {"name": "OnionAggregate.exe", "browser_download_url": "https://example.com/win.exe", "size": 100},
            {"name": "OnionAggregate-macos-arm64.zip", "browser_download_url": "https://example.com/mac.zip", "size": 200},
        ],
    )
    asset = select_release_asset(rel)
    assert asset is not None
    assert asset["name"] == "OnionAggregate.exe"


def test_ios_rounded_icons_generated() -> None:
    from PIL import Image

    root = Path(__file__).resolve().parent.parent
    png = root / "assets" / "icon.png"
    root_png = root / "icon.png"
    ico = root / "assets" / "icon.ico"
    icns = root / "assets" / "icon.icns"
    assert png.is_file() and ico.is_file() and icns.is_file()
    img = Image.open(png).convert("RGBA")
    # Corner pixel (0, 0) must be transparent due to iOS rounding
    assert img.getpixel((0, 0))[3] == 0
    assert root_png.read_bytes() == png.read_bytes()
