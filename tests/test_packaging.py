"""Pakovanje: numpy ne sme u paket (numpy 2.x ruši program na procesorima bez SSE4.2)."""

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from dnevnik import diagnostics

ROOT = Path(__file__).resolve().parents[1]


def test_spec_excludes_numpy():
    spec = (ROOT / "packaging" / "DnevnikBrzePoste.spec").read_text(encoding="utf-8")
    excludes = re.search(r"excludes=\[([^\]]*)\]", spec).group(1)
    assert '"numpy"' in excludes


def test_app_works_without_numpy(tmp_path):
    """Isto kao u paketu: numpy nije dostupan, a Excel i PDF izvoz rade (openpyxl ga ne zahteva)."""
    script = f"""
import sys
sys.modules["numpy"] = None  # import numpy -> ImportError, kao kada nije u paketu
from dnevnik.services.exports import ReportInfo, export_pdf, export_xlsx
from dnevnik.services.shipments import Totals
import dnevnik.ui.main_window  # isti lanac uvoza kao pri pokretanju programa
info = ReportInfo(title="t", company_label="f", period_label="p")
t = Totals()
export_xlsx([], t, info, {str(tmp_path / 'a.xlsx')!r})
export_pdf([], t, info, {str(tmp_path / 'a.pdf')!r})
assert "numpy" not in sys.modules or sys.modules["numpy"] is None
print("OK")
"""
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, env=env, timeout=120)
    assert out.returncode == 0, out.stderr
    assert "OK" in out.stdout


def test_check_no_numpy_skipped_when_not_frozen(monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    assert "preskočeno" in diagnostics.check_no_numpy()


def test_check_no_numpy_fails_when_bundled(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object())
    with pytest.raises(AssertionError):
        diagnostics.check_no_numpy()


def test_check_no_numpy_ok_when_absent(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)
    assert diagnostics.check_no_numpy() == "numpy nije u paketu"


def test_system_info_kept_when_library_fails(tmp_path, monkeypatch):
    """Ako biblioteka padne pri učitavanju (kao numpy u 0.2.0), podaci o sistemu ostaju u izveštaju."""
    import builtins

    real_import = builtins.__import__

    def failing_import(name, *args, **kwargs):
        if name == "openpyxl":
            raise RuntimeError("simulirani pad biblioteke")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", failing_import)
    report = diagnostics.Report(tmp_path)
    with pytest.raises(RuntimeError):
        diagnostics._system_info(report)
    text = "\\n".join(report.lines)
    assert "Python:" in text and "Procesor (mogućnosti):" in text


def test_cpu_features_on_windows_arm64(monkeypatch):
    """Na Windows ARM64 nema SSE/AVX provere (to su x86 instrukcije)."""
    import sysconfig

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sysconfig, "get_platform", lambda: "win-arm64")
    assert diagnostics._cpu_features().startswith("ARM64")


def test_arm64_build_script_matches_other_windows_scripts():
    script = (ROOT / "packaging" / "build_windows_arm64.bat").read_bytes()
    assert b"\r\n" in script  # Windows kraj reda, kao ostale .bat skripte
    text = script.decode("ascii")
    assert "sysconfig.get_platform()=='win-arm64'" in text
    assert "build\\dist-win-arm64" in text and "packaging\\DnevnikBrzePoste.spec" in text
    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    assert "runner: windows-11-arm" in workflow and "arch: arm64" in workflow


def test_check_https_certificates(monkeypatch):
    from dnevnik.services import updates

    monkeypatch.setattr(updates, "certificate_count", lambda: 140)
    assert diagnostics.check_https_certificates() == "korenskih sertifikata: 140 (sistem + certifi)"
    monkeypatch.setattr(updates, "certificate_count", lambda: 0)
    with pytest.raises(AssertionError, match="sertifikata"):
        diagnostics.check_https_certificates()
    monkeypatch.setattr(updates, "certificate_count", lambda: 140)
    monkeypatch.setattr(updates, "certifi_file", lambda: None)
    with pytest.raises(AssertionError, match="certifi"):
        diagnostics.check_https_certificates()


def test_release_contains_only_programs():
    """Zahtev vlasnika (2026-12-06): u izdanju samo programi, bez fajlova dijagnostike."""
    workflow = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    create = [line for line in workflow.splitlines() if "gh release create" in line]
    assert len(create) == 1 and "dist/DnevnikBrzePoste-*" in create[0] and "dist/*" not in create[0]
    assert "packaging/pokreni-dijagnostiku.bat" in workflow  # link za tehničku proveru ostaje u opisu izdanja


@pytest.mark.parametrize("name,rights", [("index.html", "Sva prava zadržana"), ("index-en.html", "All rights reserved")])
def test_manual_files_and_links(name, rights):
    """Uputstvo: slike postoje, unutrašnji linkovi vode na postojeća poglavlja, autor i prava su navedeni."""
    import re

    manual = ROOT / "src" / "dnevnik" / "resources" / "uputstvo" / name
    text = manual.read_text(encoding="utf-8")
    images = re.findall(r'src="([^"]+)"', text)
    assert len(images) >= 5
    for src in images:
        assert (manual.parent / src).is_file(), src
    ids = set(re.findall(r'id="([^"]+)"', text))
    for anchor in re.findall(r'href="#([^"]+)"', text):
        assert anchor in ids, anchor
    assert "Milan Janković" in text and rights in text
    assert "http://" not in text  # spoljni linkovi samo preko https


def test_english_manual_matches_serbian():
    """Ista poglavlja, linkovi, tabele, prečice i fajlovi kao u srpskom, a nazivi iz menija postoje u prevodu."""
    import re

    from dnevnik.lang_en import EN

    folder = ROOT / "src" / "dnevnik" / "resources" / "uputstvo"
    sr, en = ((folder / name).read_text(encoding="utf-8") for name in ("index.html", "index-en.html"))
    assert re.findall(r'id="([^"]+)"', sr) == re.findall(r'id="([^"]+)"', en)
    for tag in ("<section", "<h2", "<h3", "<table", "<tr", "<li", "<figure", "<nav"):
        assert sr.count(tag) == en.count(tag), tag
    assert set(re.findall(r'href="([^"]+)"', sr)) == set(re.findall(r'href="([^"]+)"', en))
    assert [s for s in re.findall(r'src="([^"]+)"', en) if not s.endswith(("-en.png", "ikona.png"))] == []
    names = {v.split("\t")[0] for v in EN.values()}
    for path in re.findall(r'<span class="meni">([^<]*)</span>', en):
        for part in path.split("→"):
            assert part.strip() in names, path


def test_manual_is_packaged():
    spec = (ROOT / "packaging" / "DnevnikBrzePoste.spec").read_text(encoding="utf-8")
    assert '"dnevnik" / "resources"' in spec  # ceo folder resources (i uputstvo) ide u program


def test_check_manual(monkeypatch, tmp_path):
    from dnevnik import paths

    assert diagnostics.check_manual().startswith("uputstvo (srpski i engleski) i 11 slika")
    fake = tmp_path / "index.html"
    fake.write_text('<img src="slike/nema.png">', encoding="utf-8")
    monkeypatch.setattr(paths, "manual_path", lambda *a: fake)
    with pytest.raises(AssertionError, match="nema.png"):
        diagnostics.check_manual()


def test_readme_and_development_guide_links_exist():
    """Slike i linkovi u README.md i RAZVOJ.md vode na fajlove koji postoje (i ne na interne dokumente)."""
    import re

    root = Path(__file__).resolve().parents[1]
    for name in ("README.md", "RAZVOJ.md"):
        text = (root / name).read_text(encoding="utf-8")
        targets = re.findall(r'src="([^"]+)"', text) + re.findall(r"\]\(([^)#]+)\)", text)
        local = [t for t in targets if not t.startswith(("http://", "https://"))]
        assert local or name == "RAZVOJ.md"
        for target in local:
            assert (root / target).exists(), f"{name}: {target}"
            assert not target.startswith(("docs/", "PROJECT_STATUS", "AGENTS")), f"{name}: {target}"


def test_installer_script_matches_update_naming_and_workflow():
    """FAZA 4e: instalacija (Inno Setup) ima ime koje provera ažuriranja traži, stalni AppId i proveru na GitHub-u."""
    from dnevnik.services import updates as u

    iss = (ROOT / "packaging" / "DnevnikBrzePoste.iss").read_text(encoding="utf-8-sig")
    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    assert "OutputBaseFilename=DnevnikBrzePoste-{#AppVersion}-windows-{#Arch}" + u.INSTALLER_SUFFIX in iss
    app_id = "397EBEA3-928E-4D42-BF0E-1F36890D4634"
    assert f"AppId={{{{{app_id}}}" in iss and app_id in workflow  # provera zapisa u Aplikacijama
    assert "PrivilegesRequired=lowest" in iss  # bez administratorskih prava
    assert 'MessagesFile: "inno\\SerbianLatin.isl"' in iss
    assert (ROOT / "packaging" / "inno" / "SerbianLatin.isl").read_text(encoding="utf-8").startswith("; *** Inno Setup")
    assert "{param:BEZPOKRETANJA|0}" in iss and "/BEZPOKRETANJA=1" in workflow
    for flag in u.INSTALLER_ARGS:  # ažuriranje iz programa koristi iste opcije koje se proveravaju na GitHub-u
        assert flag in workflow
    assert "build_installer.bat" in workflow and (ROOT / "packaging" / "build_installer.bat").is_file()
    assert "unins000.exe" in workflow and u.UNINSTALLER == "unins000.exe"
    for arch in ("x86", "x64", "arm64"):
        assert f"packaging\\build_windows_{arch}.bat" not in iss  # instalacija koristi gotov .exe
    assert '#elif Arch == "arm64"' in iss and "ArchitecturesAllowed=x64compatible" in iss
    # otvoren program se ne zatvara automatski (Restart Manager nije radio sa dva procesa zapakovanog programa):
    # instalacija i uklanjanje čekaju da ga korisnik zatvori (prijava vlasnika na v0.5.0)
    assert "CloseApplications=no" in iss and "function PrepareToInstall" in iss and "function InitializeUninstall" in iss
    assert "/CLOSEAPPLICATIONS" not in u.INSTALLER_ARGS
    assert "instalacija nije sačekala da se otvoren program zatvori" in workflow
    assert "Milan Janković" in iss and "$reg.Publisher -ne 'Milan Janković'" in workflow  # izdavač u Aplikacijama


def test_installer_uses_program_folder_portable_stays_one_file():
    """FAZA 5b: instalacija sadrži program u folderu (bez raspakivanja pri pokretanju), portable ostaje jedan fajl."""
    spec = (ROOT / "packaging" / "DnevnikBrzePoste.spec").read_text(encoding="utf-8")
    assert 'os.environ.get("DNEVNIK_PAKOVANJE") == "folder"' in spec and "COLLECT(" in spec
    iss = (ROOT / "packaging" / "DnevnikBrzePoste.iss").read_text(encoding="utf-8-sig")
    assert '-instalacija\\DnevnikBrzePoste"' in iss
    assert 'Source: "{#SourceDir}\\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs' in iss
    # stara verzija u folderu se zamenjuje u celini; uklanjanje briše i _internal
    for section in ("[InstallDelete]", "[UninstallDelete]"):
        body = iss.split(section, 1)[1].split("\n[", 1)[0]
        assert 'Type: filesandordirs; Name: "{app}\\_internal"' in body
    for arch in ("x86", "x64", "arm64"):
        bat = (ROOT / "packaging" / f"build_windows_{arch}.bat").read_bytes().decode("ascii")
        assert f"--distpath build\\dist-win-{arch} " in bat  # portable, kao do sada
        assert "set DNEVNIK_PAKOVANJE=folder" in bat
        assert f"--distpath build\\dist-win-{arch}-instalacija --workpath build\\work-win-{arch}-instalacija" in bat
    installer_bat = (ROOT / "packaging" / "build_installer.bat").read_text(encoding="ascii")
    assert "build\\dist-win-%ARCH%-instalacija\\DnevnikBrzePoste\\DnevnikBrzePoste.exe" in installer_bat
    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    assert 'Copy-Item "build\\dist-win-${{ matrix.arch }}\\DnevnikBrzePoste.exe"' in workflow  # portable u izdanje
    assert "ponovna instalacija nije obrisala stare fajlove iz _internal" in workflow
    assert "Ažuriranje sa poslednje verzije od jednog fajla" in workflow


def test_startup_measure_unpacks_again(monkeypatch, tmp_path):
    """Merenje pokretanja: novi proces se ne oslanja na već raspakovan program (pošteno poređenje sa instalacijom)."""
    from dnevnik.diagnostics import startup_command

    monkeypatch.setenv("_PYI_APPLICATION_HOME_DIR", "C:\\Temp\\_MEI123")
    monkeypatch.setenv("_MEIPASS2", "C:\\Temp\\_MEI123")
    _cmd, env = startup_command(tmp_path / "m.json", tmp_path / "t.sqlite3")
    assert env["PYINSTALLER_RESET_ENVIRONMENT"] == "1"
    assert "_PYI_APPLICATION_HOME_DIR" not in env and "_MEIPASS2" not in env


def test_windows_tests_run_beside_build_and_block_release():
    """Testovi na Windows-u idu istovremeno sa pravljenjem programa, ali bez njih nema izdanja."""
    workflow = (ROOT / ".github" / "workflows" / "build.yml").read_text(encoding="utf-8")
    jobs = dict(zip(*[iter(re.split(r"(?m)^  ([\w-]+):\n", workflow.split("\njobs:\n")[1])[1:])] * 2))
    assert "needs: [version, windows-testovi, windows, macos]" in jobs["release"]
    assert "set DNEVNIK_BUILD=testovi" in jobs["windows-testovi"]
    assert "set DNEVNIK_BUILD=program" in jobs["windows"] and "needs: version\n" in jobs["windows"]
    for arch in ("x86", "x64", "arm64"):
        assert f"arch: {arch}" in jobs["windows-testovi"] and f"arch: {arch}" in jobs["windows"]
        raw = (ROOT / "packaging" / f"build_windows_{arch}.bat").read_bytes()
        assert raw.isascii() and raw.count(b"\n") == raw.count(b"\r\n")  # cmd: ASCII i CRLF zbog goto
        script = raw.decode("ascii")
        assert script.index("goto programi") < script.index("-m pytest") < script.index('=="testovi" exit /b 0') \
            < script.index(":programi") < script.index("-m PyInstaller")


def test_mac_bundle_has_program_version():
    spec = (ROOT / "packaging" / "DnevnikBrzePoste.spec").read_text(encoding="utf-8")
    assert "version=VERSION" in spec and '"CFBundleVersion": VERSION' in spec  # do 1.2.7 je pisalo 0.0.0
