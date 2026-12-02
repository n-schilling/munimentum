"""A sealed profile asks Microsoft nothing more – no run that needs the
access, no key, no sign-in, no schedule, no export however it is started –
while everything local goes on; sealing and lifting stand in the chain."""

import json
import re
import threading
from pathlib import Path

import pytest

import app as app_mod
import auth
import evidence
from tests.test_account_binding import ALICE, key
from tests.test_app import _cfg_mit_kategorien, call, schluessel
from tests.test_app import no_ollama, sandbox  # noqa: F401 – fixtures


@pytest.fixture
def home(sandbox, no_ollama):  # noqa: F811 – test_app's sandbox, Ollama away
    return sandbox


@pytest.fixture
def server(home):
    a = app_mod.App(_cfg_mit_kategorien())
    httpd = app_mod.make_server(a, 0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield a, httpd.server_address[1]
    httpd.shutdown()
    httpd.server_close()


def _chain_kinds(home):
    path = home / evidence.EVIDENCE_DIRNAME / evidence.CHAIN
    return [json.loads(z)["kind"] for z in path.read_text(encoding="utf-8").splitlines() if z.strip()]


def test_sealing_and_lifting_through_the_api_stand_in_the_chain(server, home):
    _, port = server
    ev = evidence.Evidence(home)
    ev.append({"kind": "genesis"})
    ev.flush()
    ev.close()
    assert call(port, "GET", "/api/v1/access/seal")[1] == {"sealed": None}

    code, r = call(port, "PUT", "/api/v1/access/seal", {})
    assert code == 201 and r["sealed"]["since"]
    since = r["sealed"]["since"]
    code, r = call(port, "PUT", "/api/v1/access/seal", {})       # idempotent, date kept
    assert code == 200 and r["sealed"]["since"] == since
    assert call(port, "GET", "/api/v1/access/seal")[1] == {"sealed": {"since": since}}

    assert call(port, "DELETE", "/api/v1/access/seal")[0] == 204
    code, r = call(port, "DELETE", "/api/v1/access/seal")
    assert code == 404 and schluessel(r["error"]) == "srv.seal.none"
    assert _chain_kinds(home) == ["genesis", "sealed", "unsealed"]
    # The chain still holds line by line.
    assert evidence.walk_chain(evidence.Evidence(home))["ok"]


def test_without_a_chain_the_seal_writes_none(server, home):
    _, port = server
    assert call(port, "PUT", "/api/v1/access/seal", {})[0] == 201
    assert not (home / evidence.EVIDENCE_DIRNAME / evidence.CHAIN).exists()


def test_a_sealed_profile_takes_no_key_and_begins_no_sign_in(server, home):
    a, port = server
    auth.seal(home)
    code, r = call(port, "PUT", "/api/v1/access/token", {"token": key(ALICE)})
    assert code == 409 and schluessel(r["error"]) == "srv.profile.sealed"
    assert not app_mod.read_token()
    code, r = call(port, "POST", "/api/v1/access/session", {})
    assert code == 409 and schluessel(r["error"]) == "srv.profile.sealed"
    assert a.device_login is None


def test_a_sealed_profile_starts_no_run_that_asks_microsoft(server, home):
    a, port = server
    app_mod.write_token(key(ALICE))
    auth.seal(home)
    code, r = call(port, "POST", "/api/v1/runs", {"outlook": True})
    assert code == 409 and schluessel(r["error"]) == "srv.profile.sealed"
    ok, why = a.launch({"outlook": True, "index": True})
    assert not ok and why["k"] == "srv.profile.sealed"
    assert not a.jobs.busy


def test_a_sealed_profile_still_runs_what_stays_local(home, monkeypatch):
    """Only the steps that ask Graph are held: the refusal comes from the
    seal for an export, never for the index alone."""
    a = app_mod.App(_cfg_mit_kategorien())
    auth.seal(home)

    class Past(Exception):
        pass

    def past_the_gate(*args, **kw):
        raise Past

    monkeypatch.setattr(app_mod, "build_steps", past_the_gate)
    with pytest.raises(Past):
        a.launch({"index": True})


def test_the_status_of_a_sealed_profile_asks_for_no_access_and_plans_nothing(home):
    cfg = _cfg_mit_kategorien()
    cfg["schedule"] = {**cfg["schedule"], "enabled": True}
    a = app_mod.App(cfg)
    assert a.status()["wizard"] == "token"                # no key, not sealed
    auth.seal(home)
    st = a.status()
    assert st["wizard"] != "token" and st["schedule_next"] is None


def test_the_schedule_of_a_sealed_profile_rests(home, monkeypatch):
    cfg = _cfg_mit_kategorien()
    cfg["schedule"] = {**cfg["schedule"], "enabled": True}
    a = app_mod.App(cfg)
    app_mod.write_token(key(ALICE))
    auth.seal(home)
    asked = []
    monkeypatch.setattr(a, "launch", lambda *args, **kw: asked.append(args) or (True, {}))
    a.scheduler.last_run = None
    a.scheduler._tick()
    assert asked == []
    said = [z["text"] for z in a.jobs.lines if isinstance(z["text"], dict)]
    assert not [z for z in said if z["k"].startswith("srv.sched.")]


def test_an_export_of_a_sealed_profile_ends_before_it_builds_a_client(home, monkeypatch, capsys):
    """The hard guard: whatever started the export, it asks nothing."""
    import settings
    monkeypatch.setattr(settings, "config_path", lambda: home / "app_config.json")
    auth.seal(home)
    built = []
    monkeypatch.setattr(auth, "modus", lambda: "token")
    monkeypatch.setattr(auth, "load_pasted_token", lambda: key(ALICE))
    with pytest.raises(auth.ProfileSealed):
        auth.waehle_zugang(lambda tok: built.append(tok), lambda **kw: built.append("login"))
    assert built == [] and "srv.profile.sealed" in capsys.readouterr().out
    auth.unseal(home)
    assert auth.waehle_zugang(lambda tok: built.append(tok) or "client", None) == "client"
    assert len(built) == 1


def test_an_unreadable_seal_still_seals(home):
    (home / auth.SEAL_FILE).write_text("{not json", encoding="utf-8")
    assert auth.sealed(home) == {"since": None}
    assert auth.seal(home) == ({"since": None}, False)


ASKS_MICROSOFT = re.compile(
    r"\b(runExport|pruefeVollstaendigkeit|gleicheOrdnerAb|vollSync|syncQuelle|sharepointVorschau"
    r"|holeQuelle|planAbgleichen|addrSyncNow|spSyncNow|addrRun)\("
    r"|archivAktion\(&quot;(nachholen|neu-aufbauen)")


def test_every_button_that_asks_microsoft_is_greyed_by_the_seal():
    """A button whose run would ask Microsoft carries `data-needs-access`
    (static markup) or `needsAccess()` (drawn markup), so a sealed profile
    greys it instead of answering a click with a refusal."""
    page = (Path(app_mod.__file__).parent / "page.html").read_text(encoding="utf-8")
    seen, bare = 0, []
    for m in re.finditer(r"onclick=\\?\"|tun: '", page):
        handler = re.split(r"\\?\"|'\}|, needs", page[m.end():m.end() + 200])[0]
        if not ASKS_MICROSOFT.search(handler):
            continue
        seen += 1
        if m.group(0) == "tun: '":
            tag = page[m.start():page.index("}", m.start())]
        else:
            start = page.rfind("<button", 0, m.start())
            tag = page[start:page.index(">", m.end() + len(handler))]
        if "needsAccess" not in tag and "data-needs-access" not in tag:
            bare.append(f"line {page.count(chr(10), 0, m.start()) + 1}: {handler[:60]}")
    assert seen >= 25, seen                     # the scan still finds them
    assert not bare, bare
    # The buttons drawn by a helper: the address rows' "Sync now", a
    # notebook's, and the source cards and schedule as whole groups.
    assert "class=\"mini\"' + needsAccess() + ' onclick=\"' + action" in page
    assert "'<button class=\"mini\"' + needsAccess() + '>' + esc(t('cadence.sync_now'))" in page
    for group in ("qk-outlook", "qk-teams", "qk-onedrive", "qk-sharepoint", "qk-planner",
                  "qk-todo", "qk-onenote", "sched-fields", "ana-check-pick"):
        assert re.search(rf'id="{group}"[^>]*data-needs-access="group"', page), group
    assert not re.search(r'id="qk-upload"[^>]*data-needs-access', page)
    # Every source's settings – rules, cadences, addresses – go as a block;
    # what only shows something stays on.
    assert page.count('<div class="qinhalt" data-needs-access="group">') == 7
    assert '<div class="qinhalt">' not in page
    assert len(re.findall(r'data-stays-on onclick="zeigeExportliste\(', page)) >= 6
