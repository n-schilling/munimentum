#!/usr/bin/env python3
"""
auth.py – signing in to Microsoft Graph, once for all scripts.

There are two paths, and they differ in exactly one property that means
everything for the schedule:

  Access key  A ready-made access token, fetched by hand from Graph Explorer.
  (default)   Needs nobody from IT, but is valid for only a few hours and
              cannot be renewed. Once it expires, every run stalls until
              someone pastes a new one.

  Sign-in     A real sign-in via MSAL. The on-disk cache holds a refresh
              token from which fresh access tokens can be issued for weeks –
              so the schedule survives even a reboot. The default is
              Microsoft's own public application "Graph Command Line Tools",
              which needs no registration; anyone with their own app
              registration enters its client ID and tenant.

Both are configurable via settings.py, so they apply equally to the app and
to a manual call in the terminal. This module does not know app.py and must
never know it – the scripts have to run without the app.

What does NOT live here: the HTTP layer. The scripts have different timeouts,
throttling rules and retry counters, and merging those would mean hiding real
differences. What is shared is what truly was the same: reading the key and
signing in.
"""

import os
import sys
from pathlib import Path

import progress
import settings

# Microsoft's own public application. It is pre-approved in practically every
# tenant – which is why the sign-in path works without a single question to
# IT. A custom registration is only needed if the tenant explicitly demands
# one.
STANDARD_CLIENT_ID = "14d82eec-204b-4c2f-b7e8-296a70dab67e"
STANDARD_TENANT = "organizations"

TOKEN_DATEI = "gx_token.txt"
CACHE_DATEI = "msal_cache.bin"

RES = "https://graph.microsoft.com/"


class TokenExpired(RuntimeError):
    """A 401 in key mode – no renewal is possible there."""


# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
def modus():
    """"token" (default) or "login".

    Anything unknown yields "token": the path that always works is also the
    one a typo should fall back to.
    """
    roh = (os.environ.get("GRAPH_AUTH")
           or settings.value("auth_mode") or "token")
    roh = str(roh).strip().lower()
    return "login" if roh == "login" else "token"


def client_id():
    return (os.environ.get("GRAPH_CLIENT_ID")
            or settings.value("client_id") or STANDARD_CLIENT_ID)


def tenant():
    return (os.environ.get("GRAPH_TENANT")
            or settings.value("tenant") or STANDARD_TENANT)


def authority():
    return f"https://login.microsoftonline.com/{tenant()}"


def eigene_registrierung():
    """Does the sign-in point at a custom app registration?"""
    return (client_id(), tenant()) != (STANDARD_CLIENT_ID, STANDARD_TENANT)


def device_code():
    """Code login instead of a browser – for machines without a display."""
    return settings.flag("GRAPH_DEVICE_CODE", "device_code")


# --------------------------------------------------------------------------
# Key mode
# --------------------------------------------------------------------------
def token_datei():
    return settings.config_path().parent / TOKEN_DATEI


def load_pasted_token():
    """Read the pasted access key – environment beats file.

    Tolerates whatever comes along when copying from Graph Explorer: quotes,
    a leading "Bearer ", line breaks.
    """
    val = os.environ.get("GRAPH_TOKEN")
    if not val:
        # First next to the call, then in the data directory. The order is
        # the documented one: "put gx_token.txt next to this script" –
        # whoever does that should win with it.
        for p in (Path(TOKEN_DATEI), token_datei()):
            try:
                if p.exists():
                    val = p.read_text(encoding="utf-8")
                    break
            except OSError:
                continue
    if not val:
        return None
    val = val.strip().strip('"').strip("'").strip()
    if val.lower().startswith("bearer "):
        val = val[7:].strip()
    return val or None


# --------------------------------------------------------------------------
# Login mode
# --------------------------------------------------------------------------
def cache_datei():
    return settings.config_path().parent / CACHE_DATEI


class _Cache:
    """MSAL cache on disk – the reason the schedule keeps going.

    Without it the refresh token lives only in memory: one app restart, and
    the next sign-in is manual again. The file contains exactly this refresh
    token and is therefore created readable only by its owner.
    """

    def __init__(self, pfad):
        import msal
        self.pfad = Path(pfad)
        self.cache = msal.SerializableTokenCache()
        try:
            if self.pfad.exists():
                self.cache.deserialize(self.pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass                      # broken cache = sign in once more

    def sichern(self):
        if not self.cache.has_state_changed:
            return
        try:
            self.pfad.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.pfad.with_name(self.pfad.name + ".tmp")
            tmp.write_text(self.cache.serialize(), encoding="utf-8")
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass                  # Windows does not know the mode
            tmp.replace(self.pfad)
        except OSError:
            pass                      # no write permission: fresh per run then


def cache_leeren():
    """Sign out: discard the refresh token."""
    try:
        cache_datei().unlink(missing_ok=True)
        return True
    except OSError:
        return False


class Login:
    """Sign-in via MSAL, with silent renewal.

    `scopes` comes from the calling script – Outlook needs different
    permissions than Teams, and requesting more than necessary would be poor
    style towards whoever has to consent.
    """

    def __init__(self, scopes, ausgabe=print, client=None, mandant=None):
        # `client`/`mandant` is passed through by the app: it manages its own
        # configuration and does not first write it into a file that
        # settings.py then reads back. Without them, whatever is configured
        # applies – so a manual call in the terminal stays unchanged.
        import msal
        self.scopes = list(scopes)
        self.ausgabe = ausgabe
        self._cache = _Cache(cache_datei())
        self.app = msal.PublicClientApplication(
            client or client_id(),
            authority=f"https://login.microsoftonline.com/{mandant or tenant()}",
            token_cache=self._cache.cache)
        self.account = None
        self.token = None
        self.fehler = ""

    # -- internal ---------------------------------------------------------
    def _fertig(self, res):
        if not res or "access_token" not in res:
            return False
        self.token = res["access_token"]
        # The account the answer is for – a cache may hold more than one.
        ident = identity(res.get("id_token_claims"))
        accs = self.app.get_accounts()
        match = [a for a in accs if ident and same_account(ident, account_identity(a) or {})]
        self.account = match[0] if match else self.account or (accs[0] if accs else None)
        self._cache.sichern()
        return True

    def _still(self):
        """Renew from the cache without bothering the user – only the
        account the profile is bound to, when it is bound."""
        accs = self.app.get_accounts()
        bound = bound_account(self._cache.pfad.parent)
        if bound:
            accs = [a for a in accs if same_account(bound, account_identity(a) or {})]
        for acc in ([self.account] if self.account in accs else []) or accs:
            if not acc:
                continue
            self.account = acc
            if self._fertig(self.app.acquire_token_silent(self.scopes, account=acc)):
                return True
        return False

    def _interaktiv(self):
        if device_code():
            flow = self.app.initiate_device_flow(scopes=self.scopes)
            if "user_code" not in flow:
                raise RuntimeError("Device-Flow fehlgeschlagen: "
                                   + str(flow.get("error_description")))
            self.ausgabe("\n" + flow["message"] + "\n")
            return self.app.acquire_token_by_device_flow(flow)
        return self.app.acquire_token_interactive(scopes=self.scopes,
                                                  prompt="select_account")

    # -- external ---------------------------------------------------------
    def anmelden(self, nur_still=False, weich=False):
        """Obtain a token.

        `nur_still` does not ask the user – the schedule sets this: nobody
        is sitting at the screen there, and a sign-in window that opens at
        three in the morning and waits until dawn helps no one.

        `weich` returns False on failure instead of aborting. The Teams
        export needs this: it first requests channel permissions and, if
        nobody grants them, signs in again with chat-only access.
        """
        if self._still():
            return True
        if nur_still:
            return False
        res = self._interaktiv()
        if self._fertig(res):
            return True
        if weich:
            self.fehler = (res or {}).get("error_description", "") or ""
            return False
        raise SystemExit("Anmeldung fehlgeschlagen: "
                         + ((res or {}).get("error_description") or "unbekannt"))

    def erneuern(self):
        """After a 401: renew silently, otherwise sign in again."""
        if self._still():
            return
        if not self._fertig(self._interaktiv()):
            raise SystemExit("Token-Erneuerung fehlgeschlagen.")

    def headers(self):
        return {"Authorization": f"Bearer {self.token}"}


class DeviceLogin:
    """Sign-in via device code, in two steps.

    For the UI in the browser this is the only sensible path: a native
    sign-in window (acquire_token_interactive) belongs to an application
    with its own window – this one has none. Instead the page shows a code
    to enter on a Microsoft page, and waits.

    Split into `start` and `warten` because `warten` blocks until the user
    is done: the caller puts it into a thread of its own and can display
    the code in the meantime.
    """

    def __init__(self, scopes, client=None, mandant=None, home=None):
        self.login = Login(scopes, ausgabe=lambda *_: None,
                           client=client, mandant=mandant)
        self.flow = None
        self.home = home                 # the profile folder whose binding holds
        self.bound = None                # its binding, read as the sign-in completes
        self.identity = None             # who signed in, once someone did

    def start(self):
        self.flow = self.login.app.initiate_device_flow(scopes=self.login.scopes)
        if "user_code" not in self.flow:
            raise RuntimeError(str(self.flow.get("error_description")
                                   or "Gerätecode nicht erhalten"))
        return {"code": self.flow["user_code"],
                "url": self.flow.get("verification_uri")
                or "https://microsoft.com/devicelogin",
                "expires_in": int(self.flow.get("expires_in") or 900)}

    def warten(self):
        """Blocks until consent. Returns (ok, message)."""
        try:
            res = self.login.app.acquire_token_by_device_flow(self.flow)
        except Exception as e:                   # noqa: BLE001 – never kill the thread
            return False, f"{type(e).__name__}: {e}"
        self.identity = identity((res or {}).get("id_token_claims"))
        # Read now, not at the start: a key may have bound the profile
        # while the code waited.
        self.bound = bound_account(self.home or cache_datei().parent)
        if self.refused():
            # Another mailbox than the profile's: nothing is saved – the
            # cache on disk is written only by _fertig.
            return False, ""
        if self.login._fertig(res):
            return True, ""
        return False, ((res or {}).get("error_description") or "abgebrochen")

    def refused(self):
        """Did someone other than the profile's account sign in?"""
        return bool(self.bound and self.identity and not same_account(self.bound, self.identity))


def angemeldet(heim=None):
    """Is a usable cache present? Without asking the user – and without
    asking Microsoft.

    For the UI: it should be able to show the state without ripping open a
    sign-in window. `heim` asks another profile's folder instead of this
    process's own – the chooser tells archives apart by account.

    The accounts are read from the cache file itself. An MSAL application
    built just to call get_accounts() first fetches the tenant's discovery
    document from login.microsoftonline.com – a call out (0.3 s measured)
    for a question the file on disk answers, and the status asked it on
    every poll.
    """
    accs = _cached_accounts(heim)
    return (accs[0].get("username") or True) if accs else None


def _cached_accounts(heim=None):
    """The account records of the sign-in's cache file, in its order;
    [] without one. Read from the file alone (see angemeldet)."""
    try:
        import msal
    except ImportError:
        return []
    datei = Path(heim) / CACHE_DATEI if heim else cache_datei()
    if not datei.exists():
        return []
    try:
        cache = msal.SerializableTokenCache()
        cache.deserialize(datei.read_text(encoding="utf-8"))
        return list(cache.search(msal.TokenCache.CredentialType.ACCOUNT))
    except Exception:                            # noqa: BLE001 – an unreadable cache names nobody
        return []


def token_claims(token):
    """Read a JWT's payload without verifying the signature. {} if not one.

    Display only (account, expiry, permissions) – the token is validated
    by Graph on the first call anyway.
    """
    import base64
    import json
    parts = (token or "").split(".")
    if len(parts) < 2:
        return {}
    body = parts[1] + "=" * (-len(parts[1]) % 4)
    try:
        claims = json.loads(base64.urlsafe_b64decode(body).decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}
    return claims if isinstance(claims, dict) else {}


def claims_account(claims):
    """The account a token's claims name, None when they name none."""
    account = (claims.get("upn") or claims.get("preferred_username")
               or claims.get("unique_name"))
    return account if isinstance(account, str) and account else None


def identity(claims):
    """Who a token's (or a sign-in's id token's) claims are: the directory
    (`tid`), the person in it (`oid`) and the address for display. None
    when the claims name nobody. The address alone is no identity – it can
    be renamed; the object id stays."""
    if not isinstance(claims, dict):
        return None
    tid, oid = claims.get("tid"), claims.get("oid")
    ident = {"tid": tid if isinstance(tid, str) and tid else None,
             "oid": oid if isinstance(oid, str) and oid else None,
             "account": claims_account(claims)}
    return ident if ident["oid"] or ident["account"] else None


def account_identity(acc):
    """The identity of an MSAL account record, as a key or an id token of
    it names it: the object in the tenant signed into (`local_account_id`,
    `realm`) – for a guest that is not the home account `home_account_id`
    names ("<oid>.<tid>"), which only stands in where the two are missing."""
    if not isinstance(acc, dict):
        return None
    home_oid, _, home_tid = str(acc.get("home_account_id") or "").partition(".")
    return identity({"oid": acc.get("local_account_id") or home_oid,
                     "tid": acc.get("realm") or home_tid,
                     "preferred_username": acc.get("username")})


def cache_identity(heim=None):
    """The identity of the account a run renews (Login._still): the
    profile's, when the cache holds it beside others, else the first –
    from the file alone, asking nobody."""
    accs = [account_identity(a) for a in _cached_accounts(heim)]
    accs = [a for a in accs if a]
    bound = bound_account(Path(heim) if heim else cache_datei().parent)
    mine = [a for a in accs if bound and same_account(bound, a)]
    return (mine or accs or [None])[0]


def client_identity(client):
    """Who a Graph client of the exports acts as: a key's claims, or the
    signed-in account."""
    token = getattr(client, "token", None)
    if isinstance(token, str) and getattr(client, "account", None) is None:
        return identity(token_claims(token))
    return account_identity(getattr(client, "account", None))


# --------------------------------------------------------------------------
# Whose mailbox a profile holds
#
# A profile keeps one mailbox. The first access that names an account binds
# the profile to it (account.json in the profile folder); a key or a sign-in
# of another account is refused from then on, and so is a run – a key laid
# into gx_token.txt by hand included. Releasing the binding is the keeper's
# deliberate act (DELETE /access/account); the next access binds anew.
# --------------------------------------------------------------------------
BINDING_FILE = "account.json"


def bound_account(home):
    """The identity the profile folder `home` is bound to, None while it is
    bound to nobody."""
    import json
    try:
        data = json.loads((Path(home) / BINDING_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not (data.get("oid") or data.get("account")):
        return None
    return {k: data.get(k) for k in ("tid", "oid", "account", "since")}


def bound_address(home):
    """The address of the account `home` is bound to, None while unbound."""
    return (bound_account(home) or {}).get("account") or None


def _write_profile_file(home, name, data):
    """A small state file of the profile folder, written whole or not at all."""
    import json
    path = Path(home) / name
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return data


def _remove_profile_file(home, name):
    """Remove a state file of the profile folder; True when there was one."""
    try:
        (Path(home) / name).unlink()
    except FileNotFoundError:
        return False
    return True


def bind_account(home, ident, since=None):
    """Bind the profile to `ident` (`since` kept when the binding only
    takes a renamed address); returns the binding."""
    import profile_db
    return _write_profile_file(home, BINDING_FILE, {
        "tid": ident.get("tid"), "oid": ident.get("oid"), "account": ident.get("account"),
        "since": since or profile_db.now()})


def release_account(home):
    """Undo the binding; True when there was one."""
    return _remove_profile_file(home, BINDING_FILE)


# --------------------------------------------------------------------------
# A profile that no longer asks Microsoft
#
# The keeper seals a profile when its mailbox is done with – the person
# left, the mailbox is to be deleted at Microsoft – and the archive is to
# stay as it is: sealed.json in the profile folder. No step that talks to
# Graph runs any more (App.launch, and here, in waehle_zugang, for every
# export whatever started it), no key is taken, no sign-in begun, the
# schedule rests. Everything local goes on: search, cases, notes, uploads,
# the index, the archive check. Lifting the seal is the keeper's
# deliberate act too (DELETE /access/seal); both stand in the evidence
# chain.
# --------------------------------------------------------------------------
SEAL_FILE = "sealed.json"


def sealed(home):
    """The seal of the profile folder `home` – {"since"} – or None."""
    import json
    try:
        data = json.loads((Path(home) / SEAL_FILE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        # A file that cannot be read still says the keeper sealed: an
        # unreadable seal must not open the profile to Microsoft again.
        return {"since": None}
    return {"since": data.get("since") if isinstance(data, dict) else None}


def seal(home):
    """Seal the profile folder `home`; an existing seal is kept as it is.
    Returns (the seal, whether it is new)."""
    import profile_db
    have = sealed(home)
    if have:
        return have, False
    return _write_profile_file(home, SEAL_FILE, {"since": profile_db.now()}), True


def unseal(home):
    """Lift the seal; True when there was one."""
    return _remove_profile_file(home, SEAL_FILE)


def same_account(bound, ident):
    """Is `ident` the account `bound` names? By directory and object id
    where both carry them, else by the address, without case."""
    if bound.get("oid") and ident.get("oid"):
        if bound["oid"].lower() != ident["oid"].lower():
            return False
        a, b = bound.get("tid"), ident.get("tid")
        return not (a and b) or a.lower() == b.lower()
    a, b = bound.get("account"), ident.get("account")
    return bool(a and b and a.lower() == b.lower())


def stored_account(home, mode=None):
    """Whose archive the profile folder `home` holds: the account of the
    way of access in use there – the pasted key's in "token" mode, the
    sign-in's in "login" mode (`mode`; read from the folder's own
    configuration when not given) – from the files on disk, asking
    nobody. None when that way names none: a key left over from before a
    sign-in says nothing about whose archive this is.

    For the MCP server, which has no app to ask and tells its client
    whose archive it searches. The account the profile is bound to answers
    first: it is whose archive this is, whatever key lies beside it."""
    bound = bound_address(home)
    if bound:
        return bound
    if mode is None:
        # Read afresh, past settings.load: its cache holds one file, the
        # process's own, and the mode can change while a server runs.
        import json
        try:
            stored = json.loads((Path(home) / settings.CONFIG_NAME).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            stored = {}
        mode = ((stored.get("auth_mode") if isinstance(stored, dict) else None)
                or os.environ.get("GRAPH_AUTH") or "token")
    if str(mode).strip().lower() != "login":
        try:
            token = (Path(home) / TOKEN_DATEI).read_text(encoding="utf-8").strip().strip("\"'")
        except (OSError, UnicodeDecodeError):
            token = ""
        if token.lower().startswith("bearer "):
            token = token[7:]
        return claims_account(token_claims("".join(token.split())))
    try:
        account = angemeldet(heim=home)
    except Exception:                            # noqa: BLE001 – display only
        return None
    return account if isinstance(account, str) else None


# --------------------------------------------------------------------------
# For the scripts: pick a path and say which one it was
# --------------------------------------------------------------------------
class AccountRefused(SystemExit):
    """The access acts as another mailbox than the profile's – the run
    ends; no other way of access is tried in its place."""


class ProfileSealed(SystemExit):
    """The profile is sealed (sealed.json): no export asks Microsoft."""


def _of_the_profile(client):
    """The client, when it acts as the profile's account (bound_account) –
    else the run ends before it reads a thing: whatever path the access
    came by (a sign-in, the key the login mode falls back on, a key laid
    into the folder by hand), another mailbox never writes into this
    archive. The app binds; a profile bound to nobody passes."""
    bound = bound_account(settings.config_path().parent)
    ident = client_identity(client)
    if bound and ident and not same_account(bound, ident):
        progress.event("srv.account.other", "err",
                       bound=bound.get("account") or "", given=ident.get("account") or "")
        raise AccountRefused(2)
    return client


def waehle_zugang(mit_schluessel, mit_login, ausgabe=print):
    """Pick the configured access path – silently, or fail with a clear reason.

    `mit_schluessel(token)` and `mit_login()` build the respective client;
    the scripts differ (Teams negotiates the channel scope), so they come
    from there.

    The scripts only ever run as app subprocesses, so nothing here may open
    a login window: the silent cache is tried first, a pasted key is the
    fallback, and if neither carries, the run ends with a structured
    token_expired event – the app then shows its token wizard.

    A sealed profile ends the run here, before any client is built.
    """
    if sealed(settings.config_path().parent):
        progress.event("srv.profile.sealed", "err")
        raise ProfileSealed(2)
    gewaehlt = modus()
    if gewaehlt == "login":
        try:
            return _of_the_profile(mit_login(nur_still=True))    # no prompting
        except AccountRefused:
            raise
        except SystemExit:
            pass
        schluessel = load_pasted_token()
        if schluessel:
            ausgabe("Keine gültige Anmeldung im Zwischenspeicher – nutze den "
                    "hinterlegten Zugangsschlüssel für diesen Lauf.")
            return _of_the_profile(mit_schluessel(schluessel))
        progress.fehler("token_expired")
        raise SystemExit("Keine gültige Anmeldung und kein Zugangsschlüssel – "
                         "in der App anmelden oder einen Schlüssel einfügen.")
    schluessel = load_pasted_token()
    if schluessel:
        return _of_the_profile(mit_schluessel(schluessel))
    progress.fehler("token_expired")
    raise SystemExit("Kein Zugangsschlüssel hinterlegt – in der App einen "
                     "Schlüssel einfügen oder auf Anmeldung umstellen.")



def beschreibe(ausgabe=print):
    """One line about how this run signs in."""
    if modus() == "login":
        wo = ("eigene App-Registrierung" if eigene_registrierung()
              else "Microsofts öffentliche Anwendung")
        ausgabe(f"Anmeldemodus: Login ({wo}, Tenant {tenant()}).")
    else:
        ausgabe("Token-Modus aktiv – nutze Access Token aus Graph Explorer (kein Login).")


def main():
    """Self-report: which path applies, what is present.

    Also the bundle counterpart (`--run auth`): there it is the only way to
    verify, without network, that this module and msal really ship in the
    bundle. An export would otherwise notice only at the user's end.
    """
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    beschreibe()
    print(f"Client-ID: {client_id()}")
    print(f"Schlüssel: {'gefunden' if load_pasted_token() else 'keiner hinterlegt'}"
          f" ({token_datei()})")
    print(f"Cache:     {'vorhanden' if cache_datei().exists() else 'keiner'}"
          f" ({cache_datei()})")
    konto = angemeldet()
    print(f"Angemeldet: {konto if konto else 'nein'}")


if __name__ == "__main__":
    main()
