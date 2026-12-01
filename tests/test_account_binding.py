"""A profile keeps one mailbox: the first access binds it, another one is
refused – a pasted key, a sign-in, a run, a key laid on disk by hand."""

import threading
import time

import pytest

import app as app_mod
import auth
from tests.test_app import _cfg_mit_kategorien, call, make_jwt, schluessel, werte
from tests.test_app import no_ollama, sandbox  # noqa: F401 – fixtures

ALICE = {"upn": "alice.beispiel@nordwind.example", "oid": "1111", "tid": "aaaa"}
BOB = {"upn": "bob.baumeister@nordwind.example", "oid": "2222", "tid": "aaaa"}


def key(person, upn=None, exp=None):
    """A key naming `person` – and, to prove the ids decide, perhaps
    another address."""
    return make_jwt(exp=exp if exp is not None else time.time() + 3600,
                    upn=upn or person["upn"], oid=person["oid"], tid=person["tid"])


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


def test_the_first_key_binds_the_profile_and_a_key_of_another_mailbox_is_not_stored(server, home):
    a, port = server
    assert call(port, "GET", "/api/v1/access/account")[1] == {"account": None}
    alice = key(ALICE)
    code, _ = call(port, "PUT", "/api/v1/access/token", {"token": alice})
    assert code == 200
    code, r = call(port, "GET", "/api/v1/access/account")
    assert r["account"]["address"] == ALICE["upn"] and r["account"]["since"]
    since = r["account"]["since"]

    code, r = call(port, "PUT", "/api/v1/access/token", {"token": key(BOB)})
    assert code == 409 and schluessel(r["error"]) == "srv.account.other"
    assert werte(r["error"]) == {"bound": ALICE["upn"], "given": BOB["upn"]}
    assert app_mod.read_token() == alice               # Alice's key still in place

    # The ids decide, not the address: Alice renamed is still Alice – and
    # the binding names her new address from then on.
    renamed = key(ALICE, upn="alice.neu@nordwind.example")
    assert call(port, "PUT", "/api/v1/access/token", {"token": renamed})[0] == 200
    assert auth.bound_address(home) == "alice.neu@nordwind.example"
    assert auth.bound_account(home)["since"] == since


def test_an_expired_key_binds_nothing_but_is_still_refused_for_another_mailbox(server):
    _, port = server
    code, r = call(port, "PUT", "/api/v1/access/token", {"token": key(BOB, exp=time.time() - 10)})
    assert schluessel(r["error"]) == "srv.token.stale"
    assert call(port, "GET", "/api/v1/access/account")[1] == {"account": None}
    call(port, "PUT", "/api/v1/access/token", {"token": key(ALICE)})
    code, r = call(port, "PUT", "/api/v1/access/token", {"token": key(BOB, exp=time.time() - 10)})
    assert code == 409 and schluessel(r["error"]) == "srv.account.other"


def test_released_the_profile_takes_the_next_mailbox(server, home):
    a, port = server
    call(port, "PUT", "/api/v1/access/token", {"token": key(ALICE)})
    assert call(port, "DELETE", "/api/v1/access/account")[0] == 204
    assert call(port, "DELETE", "/api/v1/access/account")[0] == 404
    assert call(port, "PUT", "/api/v1/access/token", {"token": key(BOB)})[0] == 200
    assert auth.bound_account(home)["account"] == BOB["upn"]


def test_a_run_with_a_key_of_another_mailbox_laid_on_disk_is_refused(home):
    a = app_mod.App(_cfg_mit_kategorien())
    auth.bind_account(home, auth.identity(ALICE))
    app_mod.write_token(key(BOB))                   # by hand, past the route
    ok, why = a.launch({"outlook": True})
    assert not ok and why["k"] == "srv.account.other"
    assert why["v"] == {"bound": ALICE["upn"], "given": BOB["upn"]}


def test_a_profile_from_before_takes_the_account_its_access_names_at_start(home):
    a = app_mod.App(_cfg_mit_kategorien())
    app_mod.write_token(key(ALICE))
    a.account_at_start()
    assert auth.bound_account(home)["oid"] == ALICE["oid"]
    # … and one whose key names another says so, binding nothing new.
    app_mod.write_token(key(BOB))
    a.account_at_start()
    assert auth.bound_account(home)["oid"] == ALICE["oid"]
    said = [z["text"] for z in a.jobs.lines if isinstance(z["text"], dict)]
    assert [z["k"] for z in said if z["k"].startswith("srv.account.")] == ["srv.account.bound", "srv.account.other"]


def test_a_sign_in_of_another_mailbox_is_not_kept(home, monkeypatch):
    """Held before anything is saved: the cache on disk never holds Bob."""
    auth.bind_account(home, auth.identity(ALICE))
    saved = []

    class FakeLogin:
        def _fertig(self, res):
            saved.append(res)
            return True

    real = auth.DeviceLogin

    def device(scopes, client=None, mandant=None, home=None):
        d = real.__new__(real)
        d.login, d.flow, d.home, d.bound, d.identity = FakeLogin(), {}, home, None, None
        d.start = lambda: {"code": "C", "url": "https://ms.example/dev", "expires_in": 60}
        d.login.app = type("A", (), {"acquire_token_by_device_flow": staticmethod(
            lambda flow: {"access_token": "t", "id_token_claims": {
                "preferred_username": BOB["upn"], "oid": BOB["oid"], "tid": BOB["tid"]}})})()
        return d

    monkeypatch.setattr(app_mod.auth, "DeviceLogin", device)
    a = app_mod.App()
    a.login_starten()
    end = time.time() + 5
    while not (a.device_login or {}).get("done") and time.time() < end:
        time.sleep(0.02)
    assert a.device_login["ok"] is False and not saved
    assert a.device_login["refused"] == {"bound": ALICE["upn"], "given": BOB["upn"]}


def test_an_export_acting_as_another_mailbox_ends_before_it_reads(home, monkeypatch, capsys):
    """The hard guard sits where every export gets its access – whatever
    way it came by, the login mode's fallback to a key included."""
    import graph_client
    import settings
    monkeypatch.setattr(settings, "config_path", lambda: home / "app_config.json")
    auth.bind_account(home, auth.identity(ALICE))
    monkeypatch.setattr(auth, "modus", lambda: "token")
    monkeypatch.setattr(auth, "load_pasted_token", lambda: key(BOB))
    with pytest.raises(SystemExit):
        auth.waehle_zugang(graph_client.TokenClient, None)
    assert "srv.account.other" in capsys.readouterr().out
    alice = key(ALICE)
    monkeypatch.setattr(auth, "load_pasted_token", lambda: alice)
    assert auth.waehle_zugang(graph_client.TokenClient, None).token == alice

    class Signed:
        token = None
        account = {"home_account_id": "2222.aaaa", "username": BOB["upn"]}
    monkeypatch.setattr(auth, "modus", lambda: "login")
    monkeypatch.setattr(auth, "load_pasted_token", lambda: None)
    with pytest.raises(SystemExit):
        auth.waehle_zugang(None, lambda nur_still: Signed())


def test_the_chooser_and_mcp_name_the_bound_account(home):
    auth.bind_account(home, auth.identity(ALICE))
    app_mod.write_token(key(BOB))
    assert app_mod.profil_konto(home) == ALICE["upn"]
    assert auth.stored_account(home) == ALICE["upn"]


def test_the_sign_ins_cache_names_its_account(tmp_path):
    import json
    cache = {"Account": {"x": {"home_account_id": "3333.bbbb", "environment": "login.microsoftonline.com",
                               "realm": "bbbb", "local_account_id": "3333",
                               "username": "carla.chef@nordwind.example", "authority_type": "MSSTS"}}}
    (tmp_path / auth.CACHE_DATEI).write_text(json.dumps(cache), encoding="utf-8")
    assert auth.cache_identity(tmp_path) == {"tid": "bbbb", "oid": "3333",
                                             "account": "carla.chef@nordwind.example"}


def test_a_cache_with_two_accounts_renews_only_the_profiles(home):
    """A sign-in cache may hold another account beside the profile's – the
    silent renewal tries the profile's alone."""
    auth.bind_account(home, auth.identity(ALICE))
    bob = {"home_account_id": "2222.aaaa", "username": BOB["upn"]}
    alice = {"home_account_id": "1111.aaaa", "username": ALICE["upn"]}
    tried = []
    login = auth.Login.__new__(auth.Login)
    login.scopes, login.account, login.token = ["x"], None, None
    login._cache = type("C", (), {"pfad": home / auth.CACHE_DATEI, "sichern": lambda self: None})()
    login.app = type("A", (), {
        "get_accounts": lambda self: [bob, alice],
        "acquire_token_silent": lambda self, scopes, account: tried.append(account["username"]) or {
            "access_token": "t", "id_token_claims": {"oid": "1111", "tid": "aaaa"}}})()
    assert login._still() and tried == [ALICE["upn"]] and login.account is alice


def test_a_run_with_an_expired_key_binds_nothing(home):
    a = app_mod.App(_cfg_mit_kategorien())
    app_mod.write_token(key(BOB, exp=time.time() - 10))
    a.launch({"outlook": True})
    assert auth.bound_account(home) is None


def test_the_sign_ins_cache_answers_with_the_profiles_account_among_several(home):
    """Released, then Bob signed in beside Alice: the cache lists Alice
    first, the run renews Bob – and so does the check."""
    import json
    def record(oid, upn):
        return {"home_account_id": f"{oid}.aaaa", "environment": "login.microsoftonline.com",
                "realm": "aaaa", "local_account_id": oid, "username": upn, "authority_type": "MSSTS"}
    cache = {"Account": {"1": record("1111", ALICE["upn"]), "2": record("2222", BOB["upn"])}}
    (home / auth.CACHE_DATEI).write_text(json.dumps(cache), encoding="utf-8")
    assert auth.cache_identity(home)["oid"] == "1111"          # unbound: the first
    auth.bind_account(home, auth.identity(BOB))
    assert auth.cache_identity(home)["oid"] == "2222"


def test_a_guest_is_known_by_the_tenant_signed_into():
    """A guest's home account lies in another tenant – the key, the id token
    and the cache record are held by the object in the tenant signed into."""
    record = {"home_account_id": "9999.home", "local_account_id": "1111", "realm": "aaaa",
              "username": ALICE["upn"]}
    assert auth.same_account(auth.identity(ALICE), auth.account_identity(record))


def test_a_missing_tenant_does_not_make_another_person():
    assert auth.same_account({"oid": "1111", "tid": "aaaa"}, {"oid": "1111", "tid": None})
    assert not auth.same_account({"oid": "1111", "tid": "aaaa"}, {"oid": "2222", "tid": None})


def test_a_refused_sign_in_ends_the_run_without_falling_back_to_the_key(home, monkeypatch, capsys):
    import graph_client
    import settings
    monkeypatch.setattr(settings, "config_path", lambda: home / "app_config.json")
    auth.bind_account(home, auth.identity(ALICE))

    class Signed:
        token = None
        account = {"home_account_id": "2222.aaaa", "username": BOB["upn"]}
    monkeypatch.setattr(auth, "modus", lambda: "login")
    monkeypatch.setattr(auth, "load_pasted_token", lambda: key(ALICE))
    with pytest.raises(auth.AccountRefused):
        auth.waehle_zugang(graph_client.TokenClient, lambda nur_still: Signed())
    out = capsys.readouterr().out
    assert "srv.account.other" in out and "token_expired" not in out


def test_a_sign_in_is_held_against_the_binding_as_it_completes(home, monkeypatch):
    """A key bound the profile while the code waited: the sign-in that
    completes then is held against that binding."""
    real = auth.DeviceLogin
    d = real.__new__(real)
    d.home, d.flow, d.bound, d.identity = home, {}, None, None
    saved = []
    d.login = type("L", (), {"_fertig": lambda self, res: saved.append(res) or True})()
    d.login.app = type("A", (), {"acquire_token_by_device_flow": staticmethod(
        lambda flow: {"access_token": "t", "id_token_claims": {
            "preferred_username": BOB["upn"], "oid": BOB["oid"], "tid": BOB["tid"]}})})()
    auth.bind_account(home, auth.identity(ALICE))        # while the code waited
    assert d.warten()[0] is False and d.refused() and not saved
