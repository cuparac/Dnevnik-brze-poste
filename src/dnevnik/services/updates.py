"""FAZA 4b: provera i preuzimanje novih verzija programa.

Program pita samo zvanični, javni GitHub API za izdanja ovog projekta: kada korisnik klikne „Proveri
ažuriranja…“ i (od 1.1.5, zahtev vlasnika) jednom pri svakom pokretanju, ako ta provera nije isključena. Ne šalje
nikakve lične podatke — samo naziv i verziju programa (User-Agent, koji GitHub API traži). Preuzimaju se samo fajlovi sa adrese izdanja ovog projekta, a
pre upotrebe se proveravaju veličina i SHA-256 otisak koje objavljuje GitHub.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import platform
import re
import ssl
import sys
import sysconfig
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from dnevnik import APP_DIR_NAME, __version__
from dnevnik.i18n import tr

REPO = "cuparac/Dnevnik-brze-poste"
INSTALLER_SUFFIX = "-setup"  # DnevnikBrzePoste-1.0.0-windows-x86-setup.exe
UNINSTALLER = "unins000.exe"  # Inno Setup ga stavlja pored instaliranog programa
API_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=20"
RELEASES_PAGE = f"https://github.com/{REPO}/releases"
RELEASE_PAGE_PREFIX = f"https://github.com/{REPO}/releases/"
DOWNLOAD_PREFIX = f"https://github.com/{REPO}/releases/download/"
TIMEOUT = 15
CHUNK = 64 * 1024
MAX_ASSET_SIZE = 500 * 1024 * 1024

_VERSION_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
_SHA256_RE = re.compile(r"^sha256:([0-9a-f]{64})$")
_NETWORK_ERRORS = (urllib.error.URLError, ConnectionError, TimeoutError, http.client.HTTPException)


# --- provera pri pokretanju (1.1.5) -------------------------------------------------------------
SETTING_AUTO = "azuriranja.pri_pokretanju"  # "1" (podrazumevano) ili "0"
SETTING_REMIND_VERSION = "azuriranja.podseti_verzija"  # verzija za koju je korisnik izabrao „Podseti me…“
SETTING_REMIND_AFTER = "azuriranja.podseti_od"  # datum (ISO) od kog se ponovo pita za tu verziju
REMIND_DAYS = [1, 3, 7, 14, 30]
DEFAULT_REMIND_DAYS = 7


def auto_check_enabled(session) -> bool:
    from dnevnik.services.settings import get_setting

    return get_setting(session, SETTING_AUTO, "1") != "0"


def set_auto_check(session, enabled: bool) -> None:
    from dnevnik.services.settings import set_setting

    set_setting(session, SETTING_AUTO, "1" if enabled else "0")


def remind_later(session, version: str, days: int, today=None) -> "date":
    """„Podseti me za N dana“: do tog datuma se pri pokretanju ne pita za ovu verziju (za noviju se pita)."""
    from datetime import date, timedelta

    from dnevnik.services.settings import set_setting

    when = (today or date.today()) + timedelta(days=days)
    set_setting(session, SETTING_REMIND_VERSION, version)
    set_setting(session, SETTING_REMIND_AFTER, when.isoformat())
    return when


def reminder(session, today=None) -> "tuple[str, date] | None":
    """Aktivno „Podseti me…“: (verzija, datum od kog se ponovo pita) ili None."""
    from datetime import date

    from dnevnik.services.settings import get_setting

    version = get_setting(session, SETTING_REMIND_VERSION)
    try:
        after = date.fromisoformat(get_setting(session, SETTING_REMIND_AFTER) or "")
    except ValueError:
        return None
    return (version, after) if version and after > (today or date.today()) else None


def clear_reminder(session) -> None:
    from dnevnik.services.settings import set_setting

    set_setting(session, SETTING_REMIND_VERSION, None)
    set_setting(session, SETTING_REMIND_AFTER, None)


def should_ask_at_startup(session, info: "UpdateInfo", today=None) -> bool:
    """Da li pri pokretanju prikazati novu verziju: provera uključena, postoji novija verzija i korisnik nije
    za baš tu verziju izabrao „Podseti me…“ sa datumom koji još nije došao („Ne sada“ ne pamti ništa)."""
    from datetime import date

    from dnevnik.services.settings import get_setting

    if not auto_check_enabled(session) or not info.available:
        return False
    if get_setting(session, SETTING_REMIND_VERSION) != info.latest.version_text:
        return True
    try:
        after = date.fromisoformat(get_setting(session, SETTING_REMIND_AFTER) or "")
    except ValueError:
        return True
    return (today or date.today()) >= after


class UpdateError(Exception):
    """Greška pri proveri ili preuzimanju ažuriranja (poruka je za korisnika)."""


def user_agent() -> str:
    return f"{APP_DIR_NAME}/{__version__}"


def parse_version(text: str) -> tuple[int, int, int] | None:
    m = _VERSION_RE.match((text or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None  # type: ignore[return-value]


def platform_key(plat: str | None = None, machine: str | None = None) -> str | None:
    """Oznaka platforme iz naziva fajla u izdanju (npr. „windows-x86“); None ako program za nju ne postoji."""
    plat = plat or sysconfig.get_platform()
    if plat == "win32":
        return "windows-x86"
    if plat == "win-amd64":
        return "windows-x64"
    if plat == "win-arm64":
        return "windows-arm64"
    if plat.startswith("macosx"):
        machine = (machine or platform.machine()).lower()
        return "macos-arm64" if machine in ("arm64", "aarch64") else "macos-x64"
    return None


@dataclass
class Asset:
    name: str
    url: str
    size: int
    sha256: str | None


@dataclass
class Release:
    version: tuple[int, int, int]
    tag: str
    url: str
    notes: str
    published: str
    assets: list[Asset] = field(default_factory=list)

    @property
    def version_text(self) -> str:
        return ".".join(str(x) for x in self.version)

    def asset_for(self, key: str | None, installer: bool = False) -> Asset | None:
        """Fajl izdanja za platformu: portable program ili, za instaliranu verziju, instalacija (`…-setup.exe`)."""
        if not key or (installer and not key.startswith("windows-")):
            return None
        ext = ".exe" if key.startswith("windows-") else ".zip"
        ending = "-" + key + (INSTALLER_SUFFIX if installer else "")
        for asset in self.assets:
            if (asset.name.startswith(f"{APP_DIR_NAME}-") and asset.name.endswith(ext)
                    and asset.name[: -len(ext)].endswith(ending)):
                return asset
        return None


@dataclass
class UpdateInfo:
    current: tuple[int, int, int]
    latest: Release | None
    platform: str | None
    installed: bool = False  # program je instaliran (Windows instalacija), pa se ažurira novom instalacijom
    releases: list[Release] = field(default_factory=list)

    @property
    def available(self) -> bool:
        return self.latest is not None and self.latest.version > self.current

    @property
    def choices(self) -> list[Release]:
        """Verzije koje korisnik može da izabere (1.2.8): samo novije od njegove, najnovija prva. Starije se ne nude,
        jer ne bi umele da otvore bazu koju je novija nadogradila. Preskaču se one bez programa za ovu platformu."""
        if not self.available:
            return []
        return [self.latest, *(r for r in self.releases if self.current < r.version < self.latest.version
                               and r.asset_for(self.platform, installer=self.installed))]

    @property
    def asset(self) -> Asset | None:
        return self.latest.asset_for(self.platform, installer=self.installed) if self.latest else None


def parse_releases(data) -> list[Release]:
    """Iz odgovora GitHub API-ja uzima objavljena izdanja sa ispravnom oznakom verzije (najnovija prva)."""
    if not isinstance(data, list):
        raise UpdateError(tr("GitHub je vratio neočekivan odgovor (spisak izdanja nije pronađen)."))
    releases: list[Release] = []
    for item in data:
        if not isinstance(item, dict) or item.get("draft"):
            continue
        tag = str(item.get("tag_name") or "")
        version = parse_version(tag)
        if version is None:
            continue
        page = str(item.get("html_url") or "")
        if not page.startswith(RELEASE_PAGE_PREFIX):
            page = RELEASES_PAGE
        assets = []
        for a in item.get("assets") or []:
            if not isinstance(a, dict):
                continue
            url = str(a.get("browser_download_url") or "")
            name = str(a.get("name") or "")
            size = a.get("size")
            if not url.startswith(DOWNLOAD_PREFIX) or not name or "/" in name or "\\" in name:
                continue
            if not isinstance(size, int) or size <= 0 or size > MAX_ASSET_SIZE:
                continue
            m = _SHA256_RE.match(str(a.get("digest") or ""))
            assets.append(Asset(name, url, size, m.group(1) if m else None))
        releases.append(Release(version, tag, page, str(item.get("body") or ""),
                                str(item.get("published_at") or "")[:10], assets))
    releases.sort(key=lambda r: r.version, reverse=True)
    return releases


def _is_certificate_error(err: Exception) -> bool:
    return isinstance(err, ssl.SSLCertVerificationError) or isinstance(getattr(err, "reason", None),
                                                                       ssl.SSLCertVerificationError)


def _network_message(err: Exception) -> str:
    if _is_certificate_error(err):
        return (tr("Veza sa GitHub-om postoji, ali sertifikat servera nije mogao da se proveri, "
                   "pa program iz bezbednosnih razloga ne nastavlja.\nMoguće je da je na računaru "
                   "pogrešan datum i vreme ili da mrežu nadzire neki program (antivirus, proxy).\n"
                   "Novu verziju možete preuzeti sa stranice izdanja:\n{0}", RELEASES_PAGE))
    if isinstance(err, urllib.error.HTTPError):
        if err.code in (403, 429):
            return (tr("GitHub je privremeno ograničio broj provera sa ove mreže. Pokušajte ponovo za "
                       "sat vremena ili otvorite stranicu izdanja:\n{0}", RELEASES_PAGE))
        return tr("GitHub je vratio grešku {0}. Pokušajte kasnije.", err.code)
    return (tr("Nema veze sa GitHub-om. Proverite internet vezu i pokušajte ponovo.\n({0})", getattr(err, 'reason', err)))


_ssl_context: ssl.SSLContext | None = None


def certifi_file() -> str | None:
    """Lista korenskih sertifikata koja se isporučuje uz program (Mozilla, paket `certifi`)."""
    try:
        import certifi
    except ImportError:
        return None
    path = certifi.where()
    return path if os.path.isfile(path) else None


def ssl_context() -> ssl.SSLContext:
    """HTTPS sa proverom sertifikata: sertifikati sistema + lista koja se isporučuje uz program.

    Windows 10 ne drži sve korenske sertifikate unapred (preuzima ih tek kad zatreba pregledaču), a Python
    čita samo one koji su već na računaru — zato se dodaje i lista iz `certifi` (provera kod vlasnika na v0.4.0:
    „CERTIFICATE_VERIFY_FAILED“). Na macOS-u zapakovan program nema sertifikate Python-a, pa i tu pomaže ista lista.
    """
    global _ssl_context
    if _ssl_context is None:
        context = ssl.create_default_context()
        bundle = certifi_file()
        if bundle:
            context.load_verify_locations(cafile=bundle)
        _ssl_context = context
    return _ssl_context


def certificate_count() -> int:
    return len(ssl_context().get_ca_certs())


def _open(url: str, opener=None):
    request = urllib.request.Request(url, headers={"User-Agent": user_agent(),
                                                   "Accept": "application/vnd.github+json"})
    if opener is not None:
        return opener(request, timeout=TIMEOUT)
    return urllib.request.urlopen(request, timeout=TIMEOUT, context=ssl_context())


def fetch_releases(opener=None) -> list[Release]:
    try:
        with _open(API_URL, opener) as response:
            raw = response.read()
    except (*_NETWORK_ERRORS, OSError) as err:
        raise UpdateError(_network_message(err)) from err
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as err:
        raise UpdateError(tr("GitHub je vratio neočekivan odgovor.")) from err
    return parse_releases(data)


def check_for_update(current: str = __version__, fetch: Callable[[], list[Release]] = fetch_releases,
                     platform: str | None = None, installed: bool | None = None) -> UpdateInfo:
    cur = parse_version(current)
    if cur is None:
        raise UpdateError(tr("Neispravna oznaka trenutne verzije: {0}", current))
    releases = fetch()
    return UpdateInfo(cur, releases[0] if releases else None, platform if platform is not None else platform_key(),
                      is_installed() if installed is None else installed, releases)


def download_asset(asset: Asset, target_dir: Path, progress: Callable[[int, int], bool] | None = None,
                   opener=None) -> Path:
    """Preuzima fajl u `target_dir` i proverava veličinu i SHA-256.

    Upisuje u privremeni `.part` fajl i preimenuje ga tek posle uspešne provere. `progress(preuzeto, ukupno)`
    vraća False ako korisnik odustane.
    """
    if not asset.url.startswith(DOWNLOAD_PREFIX):
        raise UpdateError(tr("Adresa fajla nije sa stranice izdanja ovog programa."))
    if not asset.sha256:  # bez otiska ne može da se potvrdi da je fajl onaj koji je objavljen
        raise UpdateError(tr("GitHub nije poslao SHA-256 otisak za ovaj fajl, pa program iz bezbednosnih razloga ne "
                             "nastavlja. Pokušajte kasnije ili preuzmite novu verziju sa stranice izdanja:\n{0}",
                             RELEASES_PAGE))
    target_dir = Path(target_dir)
    target = target_dir / asset.name
    part = target_dir / (asset.name + ".part")
    digest = hashlib.sha256()
    done = 0
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        with _open(asset.url, opener) as response, open(part, "wb") as out:
            while True:
                chunk = response.read(CHUNK)
                if not chunk:
                    break
                done += len(chunk)
                if done > asset.size:
                    raise UpdateError(tr("Preuzeti fajl je veći nego što GitHub navodi — preuzimanje je prekinuto."))
                out.write(chunk)
                digest.update(chunk)
                if progress and not progress(done, asset.size):
                    raise UpdateError(tr("Preuzimanje je prekinuto."))
        if done != asset.size:
            raise UpdateError(tr("Fajl nije preuzet do kraja ({0} od {1} bajtova). Pokušajte ponovo.", done, asset.size))
        if digest.hexdigest() != asset.sha256:
            raise UpdateError(tr("SHA-256 otisak preuzetog fajla se ne slaže sa onim koji objavljuje GitHub. "
                              "Fajl nije upotrebljen."))
        os.replace(part, target)
    except UpdateError:
        part.unlink(missing_ok=True)
        raise
    except _NETWORK_ERRORS as err:
        part.unlink(missing_ok=True)
        raise UpdateError(_network_message(err)) from err
    except OSError as err:
        part.unlink(missing_ok=True)
        raise UpdateError(tr("Fajl nije mogao da se sačuva u {0}:\n{1}", target_dir, err)) from err
    return target


def can_self_update(plat: str | None = None, frozen: bool | None = None) -> bool:
    """Samo zapakovani Windows program (.exe) može sam da preuzme i pokrene novu verziju."""
    plat = plat or sysconfig.get_platform()
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    return bool(frozen) and plat.startswith("win")


def download_dir(exe: Path | None = None) -> Path:
    """Folder za novu verziju: pored postojećeg programa ako je u njega dozvoljen upis, inače Preuzimanja."""
    exe = Path(exe or sys.executable)
    folder = exe.parent
    probe = folder / f".{APP_DIR_NAME}-provera-upisa"
    try:
        probe.write_bytes(b"")
        probe.unlink()
        return folder
    except OSError:
        downloads = Path.home() / "Downloads"
        return downloads if downloads.is_dir() else Path.home()


def is_installed(exe: Path | None = None, frozen: bool | None = None) -> bool:
    """Zapakovan program instaliran Windows instalacijom (pored njega je Inno Setup-ov program za uklanjanje)."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    exe = Path(exe or sys.executable)
    return bool(frozen) and exe.suffix.lower() == ".exe" and (exe.parent / UNINSTALLER).is_file()


def installer_dir() -> Path:
    """Privremeni folder za preuzetu instalaciju nove verzije (u instalacioni folder se ne preuzima)."""
    return Path(tempfile.gettempdir()) / f"{APP_DIR_NAME}-azuriranje"


def is_installer(path: Path) -> bool:
    name = Path(path).name
    return name.startswith(f"{APP_DIR_NAME}-") and name.lower().endswith(INSTALLER_SUFFIX + ".exe")


INSTALLER_ARGS = ["/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"]  # instalacija sama čeka da se program zatvori


def remove_downloaded_installers(folder: Path | None = None, attempts: int = 120, delay: float = 0.5,
                                 sleep=time.sleep) -> int:
    """Posle ažuriranja nova verzija briše preuzete instalacije iz privremenog foldera (instalacija koja ju je
    pokrenula se još zatvara, pa se pokušava ponovo). Briše samo instalacije ovog programa. Vraća broj obrisanih."""
    folder = Path(folder or installer_dir())
    if not folder.is_dir():
        return 0
    removed = 0
    for path in [p for p in folder.iterdir() if p.is_file() and is_installer(p)]:
        for attempt in range(attempts):
            try:
                path.unlink()
                removed += 1
                break
            except FileNotFoundError:
                break
            except OSError:
                if attempt + 1 < attempts:
                    sleep(delay)
    return removed


REMOVE_OLD_ARG = "--obrisi-staru"
AFTER_UPDATE_ARG = "--posle-azuriranja"  # 1.1.8: nova verzija sačeka da se stara zatvori (jedno pokretanje)


def replaces_program(downloaded: Path, exe: Path | None = None) -> bool:
    """Nova verzija zamenjuje staru (stara se briše) kada je preuzeta u isti folder u kome je stari .exe."""
    exe = Path(exe or sys.executable)
    downloaded = Path(downloaded)
    return (exe.suffix.lower() == ".exe" and downloaded.parent.resolve() == exe.parent.resolve()
            and downloaded.resolve() != exe.resolve())


def remove_old_program(old: Path, exe: Path | None = None, attempts: int = 120, delay: float = 0.5,
                       sleep=time.sleep) -> bool:
    """Nova verzija briše staru čim se stara potpuno zatvori (Windows ne dozvoljava brisanje programa koji
    radi, pa se pokušava ponovo). Briše se samo .exe iz istog foldera, nikad sam program koji radi."""
    exe = Path(exe or sys.executable)
    old = Path(old)
    if (old.suffix.lower() != ".exe" or old.parent.resolve() != exe.parent.resolve()
            or old.resolve() == exe.resolve()):
        return False
    for attempt in range(attempts):
        try:
            old.unlink()
            return True
        except FileNotFoundError:
            return True
        except OSError:
            if attempt + 1 < attempts:
                sleep(delay)
    return False


def restart_command(db_path: Path) -> tuple[list[str], dict]:
    """Komanda za ponovno pokretanje istog programa (promena jezika ili izgleda). Nova kopija sačeka da se ova
    zatvori, kao posle ažuriranja. macOS: preko `open`, da nov prozor dođe u prvi plan."""
    from dnevnik.paths import database_path

    exe = Path(sys.executable)
    _command, kwargs = launch_command(exe)
    args = [AFTER_UPDATE_ARG]
    if Path(db_path) != database_path() or os.environ.get("DNEVNIK_DATA_DIR"):  # `open` ne prenosi promenljive
        args += ["--baza", str(db_path)]
    if not getattr(sys, "frozen", False):  # iz izvornog koda
        kwargs["cwd"] = os.getcwd()
        return [str(exe), "-m", "dnevnik", *args], kwargs
    if sys.platform == "darwin" and exe.parents[2].suffix == ".app":
        return ["open", "-n", str(exe.parents[2]), "--args", *args], kwargs
    return [str(exe), *args], kwargs


def launch_command(exe: Path, remove_old: Path | None = None) -> tuple[list[str], dict]:
    """Komanda i opcije za pokretanje nove verzije posle zatvaranja stare; `remove_old` — stari .exe koji nova
    verzija briše.

    PYINSTALLER_RESET_ENVIRONMENT: novi .exe ne sme da nasledi podešavanja raspakovanog starog programa.
    """
    env = dict(os.environ)
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    for key in [k for k in env if k.startswith("_PYI_") or k == "_MEIPASS2"]:
        env.pop(key)
    kwargs: dict = {"env": env, "cwd": str(Path(exe).parent), "close_fds": True}
    if sys.platform == "win32":
        import subprocess

        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    if is_installer(exe):  # instalacija nove verzije radi bez pitanja; posle nje se program sam pokreće
        return [str(exe), *INSTALLER_ARGS], kwargs
    command = [str(exe)] + ([REMOVE_OLD_ARG, str(remove_old)] if remove_old else [AFTER_UPDATE_ARG])
    return command, kwargs
