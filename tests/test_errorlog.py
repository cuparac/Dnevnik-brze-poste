"""FAZA 5e: dnevnik grešaka."""

import sys
import threading

import pytest

from dnevnik import errorlog


def _raise(message):
    try:
        raise ValueError(message)
    except ValueError:
        return sys.exc_info()


@pytest.fixture
def log_folder(tmp_path, monkeypatch):
    monkeypatch.setitem(errorlog._state, "folder", tmp_path)
    monkeypatch.setattr(errorlog, "_show_dialog", lambda path, exc_type: None)
    return tmp_path


def test_entry_has_technical_details_without_values(log_folder):
    path = errorlog.write_entry(*_raise("pogrešno [SQL: INSERT INTO shipment] [parameters: ('Petar Petrović',)]"))
    text = path.read_text(encoding="utf-8")
    assert path == log_folder / "greske.log"
    assert "ValueError: pogrešno" in text and "verzija" in text
    assert "test_errorlog.py, red" in text and "_raise" in text
    assert "Petar" not in text and "INSERT" not in text  # bez SQL-a i podataka


def test_long_message_is_shortened():
    _t, exc, _tb = _raise("x" * 5000)
    assert len(errorlog.safe_message(exc)) <= errorlog.MAX_MESSAGE + 1


def test_log_size_is_limited(log_folder, monkeypatch):
    monkeypatch.setattr(errorlog, "MAX_BYTES", 2000)
    for i in range(40):
        errorlog.write_entry(*_raise(f"greška {i}"))
    log, old = log_folder / "greske.log", log_folder / "greske.1.log"
    assert old.is_file()
    assert log.stat().st_size < 4000 and old.stat().st_size < 4000
    assert "greška 39" in log.read_text(encoding="utf-8")


def test_install_catches_main_and_thread_errors(log_folder, monkeypatch):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    monkeypatch.setattr(sys, "__excepthook__", lambda *a: None)  # bez ispisa u testu
    errorlog.install(log_folder)
    sys.excepthook(*_raise("u glavnoj niti"))
    t = threading.Thread(target=lambda: 1 / 0)
    t.start()
    t.join()
    text = (log_folder / "greske.log").read_text(encoding="utf-8")
    assert "u glavnoj niti" in text and "ZeroDivisionError" in text


def test_dialog_offers_open_folder(tmp_path, monkeypatch, opened_files):
    """Prozor o grešci: „Otvori folder“ otvara folder dnevnika (dialogs.open_file je zamenjen u conftest-u)."""
    import wx

    app = wx.App(False)
    monkeypatch.setitem(errorlog._state, "folder", tmp_path)
    monkeypatch.setitem(errorlog._state, "last_dialog", 0.0)
    labels = []
    monkeypatch.setattr(wx.MessageDialog, "ShowModal", lambda self: labels.append(self.GetYesLabel()) or wx.ID_YES)
    path = errorlog.write_entry(*_raise("test"))
    errorlog._show_dialog(path, ValueError)
    assert opened_files == [str(tmp_path)] and labels == ["Otvori folder"]
    # Ista greška odmah ponovo: prozor se ne otvara iznova.
    errorlog._show_dialog(path, ValueError)
    assert len(labels) == 1
    app.Destroy()
