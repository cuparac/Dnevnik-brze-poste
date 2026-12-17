"""FAZA 4b: provera i preuzimanje novih verzija (bez mreže — odgovori GitHub-a su lažirani)."""

import hashlib
import io
import json
import os
import sys
import urllib.error

import pytest

from dnevnik import __version__
from dnevnik.services import updates as u

DL = u.DOWNLOAD_PREFIX


def _asset(name, data=b"x" * 10, digest=True, url=None):
    return {"name": name, "size": len(data), "browser_download_url": url or f"{DL}v0.9.0/{name}",
            "digest": f"sha256:{hashlib.sha256(data).hexdigest()}" if digest else None}


def _release(tag, assets=(), draft=False, prerelease=True, body="Izmene"):
    return {"tag_name": tag, "draft": draft, "prerelease": prerelease, "body": body,
            "html_url": f"{u.RELEASE_PAGE_PREFIX}tag/{tag}", "published_at": "2026-12-07T10:00:00Z",
            "assets": list(assets)}


class FakeResponse(io.BytesIO):
    pass


def opener_for(payload: bytes, seen=None):
    def opener(request, timeout):
        if seen is not None:
            seen.append((request.full_url, dict(request.header_items()), timeout))
        return FakeResponse(payload)
    return opener


def test_parse_version():
    assert u.parse_version("v0.4.0") == (0, 4, 0)
    assert u.parse_version("1.10.2") == (1, 10, 2)
    assert u.parse_version("v1.0") is None and u.parse_version("nightly") is None
    assert u.parse_version(__version__) is not None


def test_platform_key():
    assert u.platform_key("win32") == "windows-x86"
    assert u.platform_key("win-amd64") == "windows-x64"
    assert u.platform_key("win-arm64") == "windows-arm64"
    assert u.platform_key("macosx-11.0-arm64", "arm64") == "macos-arm64"
    assert u.platform_key("macosx-10.13-x86_64", "x86_64") == "macos-x64"
    assert u.platform_key("linux-x86_64") is None


def test_parse_releases_filters_and_sorts():
    data = [
        _release("v0.3.1"),
        _release("v0.10.0", draft=True),  # nacrt se ne nudi
        _release("nightly"),  # neispravna oznaka
        _release("v0.4.0", assets=[
            _asset("DnevnikBrzePoste-0.4.0-windows-x86.exe"),
            _asset("dijagnostika-windows-x86.txt"),
            _asset("DnevnikBrzePoste-0.4.0-windows-x64.exe", url="https://evil.example/x.exe"),  # tuđa adresa
            _asset("DnevnikBrzePoste-0.4.0-macos-arm64.zip", digest=False),
        ]),
    ]
    releases = u.parse_releases(data)
    assert [r.tag for r in releases] == ["v0.4.0", "v0.3.1"]
    latest = releases[0]
    assert [a.name for a in latest.assets] == ["DnevnikBrzePoste-0.4.0-windows-x86.exe",
                                               "dijagnostika-windows-x86.txt",
                                               "DnevnikBrzePoste-0.4.0-macos-arm64.zip"]
    assert latest.asset_for("windows-x86").name.endswith("windows-x86.exe")  # ne fajl dijagnostike
    assert latest.asset_for("windows-x64") is None
    assert latest.asset_for("windows-arm64") is None
    assert latest.asset_for("macos-arm64").sha256 is None
    assert latest.version_text == "0.4.0" and latest.published == "2026-12-07"


def test_parse_releases_rejects_unexpected_answer():
    with pytest.raises(u.UpdateError):
        u.parse_releases({"message": "Not Found"})


def test_check_for_update():
    releases = u.parse_releases([_release("v0.5.0", [_asset("DnevnikBrzePoste-0.5.0-windows-x86.exe")])])
    info = u.check_for_update("0.4.0", fetch=lambda: releases, platform="windows-x86")
    assert info.available and info.asset.name == "DnevnikBrzePoste-0.5.0-windows-x86.exe"
    assert not u.check_for_update("0.5.0", fetch=lambda: releases, platform="windows-x86").available
    assert not u.check_for_update("0.6.0", fetch=lambda: releases, platform="windows-x86").available
    empty = u.check_for_update("0.4.0", fetch=lambda: [], platform="windows-x86")
    assert not empty.available and empty.latest is None


def test_fetch_sends_only_program_name_and_version():
    seen = []
    payload = json.dumps([_release("v0.4.0")]).encode()
    releases = u.fetch_releases(opener=opener_for(payload, seen))
    assert releases[0].tag == "v0.4.0"
    url, headers, timeout = seen[0]
    assert url == u.API_URL and timeout == u.TIMEOUT
    assert headers["User-agent"] == f"DnevnikBrzePoste/{__version__}"


def test_fetch_errors_have_serbian_messages():
    def offline(request, timeout):
        raise urllib.error.URLError("nema mreže")

    def limited(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 403, "rate limit", None, None)

    with pytest.raises(u.UpdateError, match="Nema veze sa GitHub-om"):
        u.fetch_releases(opener=offline)
    with pytest.raises(u.UpdateError, match="ograničio broj provera"):
        u.fetch_releases(opener=limited)
    with pytest.raises(u.UpdateError, match="neočekivan odgovor"):
        u.fetch_releases(opener=opener_for(b"<html>"))


def _parsed_asset(data, **kw):
    a = _asset("DnevnikBrzePoste-0.9.0-windows-x86.exe", data, **kw)
    return u.Asset(a["name"], a["browser_download_url"], a["size"], hashlib.sha256(data).hexdigest())


def test_download_checks_sha256_and_reports_progress(tmp_path):
    data = os.urandom(200_000)
    asset = _parsed_asset(data)
    steps = []
    path = u.download_asset(asset, tmp_path, progress=lambda d, t: steps.append((d, t)) or True,
                            opener=opener_for(data))
    assert path == tmp_path / asset.name and path.read_bytes() == data
    assert steps[-1] == (len(data), len(data)) and len(steps) > 1
    assert list(tmp_path.iterdir()) == [path]  # bez zaostalog .part fajla


def test_download_rejects_wrong_sha256(tmp_path):
    data = b"pravi program"
    asset = _parsed_asset(data)
    with pytest.raises(u.UpdateError, match="SHA-256"):
        u.download_asset(asset, tmp_path, opener=opener_for(b"lazni progr"[: len(data)].ljust(len(data), b"!")))
    assert list(tmp_path.iterdir()) == []


def test_download_rejects_wrong_size_and_cancel(tmp_path):
    data = b"a" * 1000
    asset = _parsed_asset(data)
    with pytest.raises(u.UpdateError, match="do kraja"):
        u.download_asset(asset, tmp_path, opener=opener_for(data[:500]))
    with pytest.raises(u.UpdateError, match="veći"):
        u.download_asset(asset, tmp_path, opener=opener_for(data + b"b"))
    with pytest.raises(u.UpdateError, match="prekinuto"):
        u.download_asset(asset, tmp_path, progress=lambda d, t: False, opener=opener_for(data))
    assert list(tmp_path.iterdir()) == []


def test_download_only_from_project_releases(tmp_path):
    asset = u.Asset("x.exe", "https://evil.example/x.exe", 1, None)
    with pytest.raises(u.UpdateError, match="nije sa stranice izdanja"):
        u.download_asset(asset, tmp_path, opener=opener_for(b"x"))


def test_download_network_error(tmp_path):
    def broken(request, timeout):
        raise ConnectionResetError("prekid")

    with pytest.raises(u.UpdateError, match="Nema veze"):
        u.download_asset(_parsed_asset(b"abc"), tmp_path, opener=broken)


def test_can_self_update():
    assert u.can_self_update("win32", frozen=True)
    assert u.can_self_update("win-arm64", frozen=True)
    assert not u.can_self_update("win32", frozen=False)  # pokrenut iz izvornog koda
    assert not u.can_self_update("macosx-11.0-arm64", frozen=True)  # .app u zip-u: ručno


def test_download_dir_next_to_program_or_downloads(tmp_path, monkeypatch):
    exe = tmp_path / "program" / "DnevnikBrzePoste.exe"
    exe.parent.mkdir()
    assert u.download_dir(exe) == exe.parent
    assert list(exe.parent.iterdir()) == []  # proba upisa ne ostavlja fajl
    home = tmp_path / "home"
    (home / "Downloads").mkdir(parents=True)
    monkeypatch.setattr(u.Path, "home", lambda: home)
    assert u.download_dir(tmp_path / "nema-foldera" / "x.exe") == home / "Downloads"


def test_launch_command_resets_pyinstaller_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", "C:/Temp/_MEI123")
    exe = tmp_path / "DnevnikBrzePoste-0.5.0-windows-x86.exe"
    command, kwargs = u.launch_command(exe)
    assert command == [str(exe), "--posle-azuriranja"] and kwargs["cwd"] == str(tmp_path)
    assert kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert "_PYI_APPLICATION_HOME_DIR" not in kwargs["env"]
    assert ("creationflags" in kwargs) == (sys.platform == "win32")


def test_launch_command_passes_old_program_to_remove(tmp_path):
    new, old = tmp_path / "DnevnikBrzePoste-0.5.0-windows-x86.exe", tmp_path / "DnevnikBrzePoste-0.4.2-windows-x86.exe"
    command, _ = u.launch_command(new, remove_old=old)
    assert command == [str(new), "--obrisi-staru", str(old)]


def test_replaces_program_only_in_same_folder(tmp_path):
    exe = tmp_path / "Dnevnik.exe"
    assert u.replaces_program(tmp_path / "DnevnikBrzePoste-0.5.0-windows-x86.exe", exe)
    assert not u.replaces_program(tmp_path / "drugi" / "DnevnikBrzePoste-0.5.0-windows-x86.exe", exe)
    assert not u.replaces_program(exe, exe)
    assert not u.replaces_program(tmp_path / "a.exe", tmp_path / "python3")  # pokrenut iz izvornog koda


def test_remove_old_program_waits_until_old_closes(tmp_path):
    exe = tmp_path / "DnevnikBrzePoste-0.5.0-windows-x86.exe"
    old = tmp_path / "DnevnikBrzePoste-0.4.2-windows-x86.exe"
    old.write_bytes(b"stara")
    real_unlink, tries, sleeps = u.Path.unlink, [], []

    def busy_unlink(self, *a, **k):  # prva dva puta stara verzija još radi (Windows ne da brisanje)
        tries.append(self)
        if len(tries) <= 2:
            raise PermissionError("u upotrebi")
        return real_unlink(self, *a, **k)

    import unittest.mock as mock
    with mock.patch.object(u.Path, "unlink", busy_unlink):
        assert u.remove_old_program(old, exe, sleep=sleeps.append)
    assert not old.exists() and len(tries) == 3 and len(sleeps) == 2


def test_remove_old_program_gives_up_and_refuses_unsafe_paths(tmp_path):
    exe = tmp_path / "DnevnikBrzePoste-0.5.0-windows-x86.exe"
    exe.write_bytes(b"nova")
    assert not u.remove_old_program(exe, exe, sleep=lambda s: None)  # nikad sam sebe
    (tmp_path / "drugi").mkdir()
    other = tmp_path / "drugi" / "x.exe"
    other.write_bytes(b"")
    assert not u.remove_old_program(other, exe, sleep=lambda s: None) and other.exists()  # drugi folder
    doc = tmp_path / "baza.sqlite3"
    doc.write_bytes(b"")
    assert not u.remove_old_program(doc, exe, sleep=lambda s: None) and doc.exists()  # samo .exe
    assert u.remove_old_program(tmp_path / "nema.exe", exe)  # već obrisana
    locked = tmp_path / "zauzet.exe"
    locked.write_bytes(b"")
    import unittest.mock as mock
    with mock.patch.object(u.Path, "unlink", side_effect=PermissionError):
        assert not u.remove_old_program(locked, exe, attempts=3, sleep=lambda s: None)


def test_ssl_context_adds_bundled_certificates_when_system_has_none(monkeypatch):
    """Windows 10 bez korenskog sertifikata GitHub-a (provera vlasnika na v0.4.0): lista iz certifi pomaže."""
    import ssl

    empty = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # kao sistem bez ijednog sertifikata
    empty.check_hostname = True
    monkeypatch.setattr(u, "_ssl_context", None)
    monkeypatch.setattr(ssl, "create_default_context", lambda: empty)
    ctx = u.ssl_context()
    assert ctx is empty and ctx.verify_mode == ssl.CERT_REQUIRED and ctx.check_hostname
    names = {dict(x[0] for x in c["subject"]).get("commonName") for c in ctx.get_ca_certs()}
    assert {"USERTrust ECC Certification Authority", "ISRG Root X1"} <= names  # GitHub API i preuzimanje
    assert u.certificate_count() > 100


def test_certifi_bundle_present():
    assert u.certifi_file() and u.certifi_file().endswith("cacert.pem")


def test_certificate_error_has_clear_message():
    import ssl

    err = urllib.error.URLError(ssl.SSLCertVerificationError(1, "certificate verify failed"))

    def failing(request, timeout):
        raise err

    with pytest.raises(u.UpdateError) as info:
        u.fetch_releases(opener=failing)
    text = str(info.value)
    assert "sertifikat" in text and "internet vezu" not in text and u.RELEASES_PAGE in text


def test_main_passes_old_program_to_new_version(monkeypatch, tmp_path):
    import dnevnik.__main__ as entry

    seen = []
    monkeypatch.setattr(entry, "run_app",
                        lambda remove_old=None, measure=None, db_path=None, after_update=False:
                        seen.append((remove_old, after_update)) or 0)
    assert entry.main(["--obrisi-staru", str(tmp_path / "stara.exe")]) == 0
    assert entry.main([]) == 0
    assert entry.main(["--posle-azuriranja"]) == 0
    assert seen == [(tmp_path / "stara.exe", False), (None, False), (None, True)]


def test_startup_measure_only_with_test_database(monkeypatch, tmp_path):
    """Merenje pokretanja (dijagnostika) nikad ne radi nad korisničkom bazom: --baza je obavezna."""
    import pytest

    import dnevnik.__main__ as entry
    from dnevnik.diagnostics import startup_command

    seen = []
    monkeypatch.setattr(entry, "run_app", lambda remove_old=None, measure=None, db_path=None, after_update=False:
                        seen.append((measure, db_path)) or 0)
    with pytest.raises(SystemExit):
        entry.main(["--meri-pokretanje", str(tmp_path / "m.json")])
    assert entry.main(["--meri-pokretanje", str(tmp_path / "m.json"), "--baza", str(tmp_path / "t.sqlite3")]) == 0
    assert seen == [(tmp_path / "m.json", tmp_path / "t.sqlite3")]
    cmd, env = startup_command(tmp_path / "m.json", tmp_path / "t.sqlite3")
    assert cmd[-4:] == ["--meri-pokretanje", str(tmp_path / "m.json"), "--baza", str(tmp_path / "t.sqlite3")]
    assert "PYTHONPATH" in env  # iz izvornog koda: dete nalazi paket dnevnik


def test_startup_does_not_load_excel_and_pdf_libraries():
    """openpyxl i ReportLab se učitavaju tek pri izveštaju ili uvozu (brže pokretanje, FAZA 5)."""
    import os  # ceo env: na Windows-u Python bez SYSTEMROOT ne radi
    import subprocess
    import sys
    from pathlib import Path

    src = Path(__file__).resolve().parent.parent / "src"
    code = ("import sys, dnevnik.__main__, dnevnik.ui.main_window; "
            "print(sorted(m for m in ('openpyxl', 'reportlab') if m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(src)})
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "[]"


# --- instalirana verzija (Windows instalacija, FAZA 4e) ---------------------------------------
def test_installed_version_gets_installer_portable_gets_exe():
    names = ["DnevnikBrzePoste-1.0.0-windows-x86.exe", "DnevnikBrzePoste-1.0.0-windows-x86-setup.exe",
             "DnevnikBrzePoste-1.0.0-windows-x64-setup.exe", "DnevnikBrzePoste-1.0.0-macos-arm64.zip"]
    releases = u.parse_releases([_release("v1.0.0", [_asset(n) for n in names])])
    portable = u.check_for_update("0.4.8", fetch=lambda: releases, platform="windows-x86", installed=False)
    installed = u.check_for_update("0.4.8", fetch=lambda: releases, platform="windows-x86", installed=True)
    assert portable.asset.name == "DnevnikBrzePoste-1.0.0-windows-x86.exe"
    assert installed.asset.name == "DnevnikBrzePoste-1.0.0-windows-x86-setup.exe"
    assert releases[0].asset_for("windows-arm64", installer=True) is None  # nema instalacije za ARM64 u izdanju
    assert releases[0].asset_for("macos-arm64", installer=True) is None
    assert releases[0].asset_for("macos-arm64").name.endswith("macos-arm64.zip")
    # starija izdanja bez instalacije: instalirana verzija tada ne nudi portable program
    old = u.parse_releases([_release("v0.4.8", [_asset("DnevnikBrzePoste-0.4.8-windows-x86.exe")])])
    assert u.check_for_update("0.4.7", fetch=lambda: old, platform="windows-x86", installed=True).asset is None


def test_is_installed_by_uninstaller_next_to_program(tmp_path):
    exe = tmp_path / "DnevnikBrzePoste.exe"
    exe.write_bytes(b"")
    assert not u.is_installed(exe, frozen=True)  # portable
    (tmp_path / "unins000.exe").write_bytes(b"")
    assert u.is_installed(exe, frozen=True)
    assert not u.is_installed(exe, frozen=False)  # iz izvornog koda


def test_launch_command_for_installer_runs_silent_setup(tmp_path):
    setup = tmp_path / "DnevnikBrzePoste-1.0.0-windows-x86-setup.exe"
    command, kwargs = u.launch_command(setup)
    assert command == [str(setup), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]
    assert kwargs["env"]["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert u.is_installer(setup) and not u.is_installer(tmp_path / "DnevnikBrzePoste-1.0.0-windows-x86.exe")
    assert not u.is_installer(tmp_path / "drugi-setup.exe")


def test_installer_dir_is_temporary_folder():
    import tempfile
    from pathlib import Path

    assert u.installer_dir().parent == Path(tempfile.gettempdir())


def test_remove_downloaded_installers(tmp_path):
    setup = tmp_path / "DnevnikBrzePoste-1.0.0-windows-x86-setup.exe"
    setup.write_bytes(b"x")
    other = tmp_path / "nesto-drugo-setup.exe"
    other.write_bytes(b"x")
    assert u.remove_downloaded_installers(tmp_path) == 1
    assert not setup.exists() and other.exists()  # briše samo instalacije ovog programa
    assert u.remove_downloaded_installers(tmp_path / "nema") == 0
    # instalacija se još zatvara: pokušava se ponovo
    setup.write_bytes(b"x")
    real_unlink = type(setup).unlink
    tries = []

    def flaky_unlink(self, missing_ok=False):
        tries.append(1)
        if len(tries) < 3:
            raise PermissionError("u upotrebi")
        real_unlink(self)

    import pathlib
    original = pathlib.Path.unlink
    pathlib.Path.unlink = flaky_unlink
    try:
        assert u.remove_downloaded_installers(tmp_path, sleep=lambda s: None) == 1
    finally:
        pathlib.Path.unlink = original
    assert len(tries) == 3 and not setup.exists()


def test_startup_check_decision_and_remind_later(session):
    """1.1.5: provera pri pokretanju — uključena od početka; „Podseti me za N dana“ važi samo za tu verziju."""
    from datetime import date

    releases = u.parse_releases([_release("v9.0.0", prerelease=False)])
    info = u.check_for_update("1.1.5", fetch=lambda: releases, platform="windows-x86")
    today = date(2026, 12, 11)
    assert u.auto_check_enabled(session) and u.should_ask_at_startup(session, info, today)
    assert u.remind_later(session, "9.0.0", 7, today) == date(2026, 12, 18)
    assert not u.should_ask_at_startup(session, info, date(2026, 12, 17))
    assert u.should_ask_at_startup(session, info, date(2026, 12, 18))  # rok je prošao: pita ponovo
    newer = u.check_for_update("1.1.5", fetch=lambda: u.parse_releases([_release("v9.1.0", prerelease=False)]),
                               platform="windows-x86")
    assert u.should_ask_at_startup(session, newer, date(2026, 12, 12))  # novija verzija: pita odmah
    current = u.check_for_update("9.1.0", fetch=lambda: releases, platform="windows-x86")
    assert not u.should_ask_at_startup(session, current, today)  # nema novije verzije
    u.set_auto_check(session, False)
    assert not u.auto_check_enabled(session) and not u.should_ask_at_startup(session, newer, today)


def test_reminder_and_clear(session):
    from datetime import date

    today = date(2026, 12, 11)
    assert u.reminder(session, today) is None
    u.remind_later(session, "9.0.0", 3, today)
    assert u.reminder(session, today) == ("9.0.0", date(2026, 12, 14))
    assert u.reminder(session, date(2026, 12, 14)) is None  # rok je došao: više nije odloženo
    u.clear_reminder(session)
    assert u.reminder(session, today) is None



HOLD_LOCK = """
import sys, time, wx
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from dnevnik import single_instance as si
app = wx.App(False)
lock = si.acquire(Path(sys.argv[2]), 0)
print("drzi" if lock else "zauzeto", flush=True)
time.sleep(float(sys.argv[3]))
"""


def test_single_instance_lock(tmp_path):
    """1.1.8: dok drugi proces drži bravu za istu bazu, program se ne pokreće (ni posle čekanja); druga baza može;
    kad se taj proces zatvori, brava je slobodna (i za čekanje posle ažuriranja)."""
    import subprocess
    import time
    from pathlib import Path

    import wx

    from dnevnik import single_instance as si

    src = str(Path(si.__file__).resolve().parents[1])
    db = tmp_path / "dnevnik.sqlite3"
    name = si.lock_name(db)
    assert name.startswith("DnevnikBrzePoste-") and not set(name) & set("/\\ :")
    assert si.lock_name(tmp_path / "." / "dnevnik.sqlite3") == name
    assert si.lock_name(tmp_path / "druga.sqlite3") != name
    app = wx.App(False) if not wx.GetApp() else None
    holder = subprocess.Popen([sys.executable, "-c", HOLD_LOCK, src, str(db), "3"], stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "drzi"
        waits = []
        assert si.acquire(db, 0.6, sleep=lambda s: (waits.append(s), time.sleep(s))) is None
        assert waits and set(waits) == {si.POLL_S}
        other = si.acquire(tmp_path / "druga.sqlite3", 0)
        assert other is not None
        del other
        start = time.monotonic()
        mine = si.acquire(db, 30)  # kao posle ažuriranja: čeka da se drugi proces zatvori
        assert mine is not None and time.monotonic() - start < 15
        del mine
    finally:
        holder.kill()
        holder.wait()
        if app:
            app.Destroy()
