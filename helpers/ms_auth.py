import json
import os
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

from helpers.platform_helper import IS_WINDOWS

# Official Minecraft Nintendo Switch public client ID (supports device code flow without Azure approval)
CLIENT_ID = "00000000441cc96b"

MS_CONNECT_URL = "https://login.live.com/oauth20_connect.srf"
MS_TOKEN_URL = "https://login.live.com/oauth20_token.srf"
SCOPE = "service::user.auth.xboxlive.com::MBI_SSL"
XBL_URL = "https://user.auth.xboxlive.com/user/authenticate"
XSTS_URL = "https://xsts.auth.xboxlive.com/xsts/authorize"
MC_LOGIN_URL = "https://api.minecraftservices.com/authentication/login_with_xbox"
MC_PROFILE_URL = "https://api.minecraftservices.com/minecraft/profile"
UA = "CreeperLess-Launcher/0.0.2"

XERR = {
    2148916233: "This Microsoft account has no Xbox profile. Sign in once at xbox.com or minecraft.net to create one.",
    2148916235: "Xbox Live isn't available in this account's country.",
    2148916236: "This account needs adult verification on Xbox.",
    2148916237: "This account needs adult verification on Xbox.",
    2148916238: "This is a child account. An adult must add it to a Microsoft family group.",
}

_state = {"acc": None}


def _log(msg):
    print(f"[MS-AUTH] {msg}", flush=True)


def _redact_payload(d):
    if not isinstance(d, dict):
        return str(d)
    safe = {}
    for k, v in d.items():
        if k in ("access_token", "refresh_token", "mc_token", "Token", "identityToken", "RpsTicket"):
            safe[k] = f"<redacted:{len(str(v))}chars>"
        else:
            safe[k] = v
    return safe


class AuthError(Exception):
    def __init__(self, msg, network=False):
        super().__init__(msg)
        self.network = network


# ---------------------------------------------------------------- http
def _request(url, data=None, headers=None, form=False, timeout=20, step="HTTP"):
    hdrs = {"User-Agent": UA, "Accept": "application/json"}
    body = None
    if data is not None:
        if form:
            body = urllib.parse.urlencode(data).encode()
            hdrs["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(data).encode()
            hdrs["Content-Type"] = "application/json"
    if headers:
        hdrs.update(headers)

    _log(f"[{step}] -> POST/GET {url} | payload={_redact_payload(data)}")
    req = urllib.request.Request(url, data=body, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read() or b"{}"
            parsed = json.loads(raw)
            _log(f"[{step}] <- HTTP {r.status} | keys={list(parsed.keys())}")
            return r.status, parsed
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            payload = json.loads(raw or b"{}")
        except ValueError:
            payload = {"raw": raw.decode("utf-8", "replace")[:300]}
        _log(f"[{step}] <- HTTP ERROR {e.code} | body={_redact_payload(payload)}")
        return e.code, payload
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        _log(f"[{step}] <- NETWORK EXCEPTION: {type(e).__name__}: {e}")
        traceback.print_exc()
        raise AuthError(f"[{step}] Network error ({type(e).__name__}): {e}", network=True)
    except Exception as e:
        _log(f"[{step}] <- UNEXPECTED EXCEPTION: {type(e).__name__}: {e}")
        traceback.print_exc()
        raise AuthError(f"[{step}] Unexpected error: {type(e).__name__}: {e}")


def _client_id():
    return os.environ.get("CREEPERLESS_MS_CLIENT_ID") or CLIENT_ID


def _sleep(cancel, secs):
    """Sleep, but wake up early if cancelled. Returns True if cancelled."""
    if cancel is not None:
        return cancel.wait(secs)
    time.sleep(secs)
    return False


# ---------------------------------------------------------------- device flow
def start_device_flow():
    _log("Starting device flow...")
    status, d = _request(
        MS_CONNECT_URL,
        {
            "client_id": _client_id(),
            "scope": SCOPE,
            "response_type": "device_code",
        },
        form=True,
        step="1-DeviceCode",
    )
    if status != 200 or "device_code" not in d:
        detail = d.get("error_description") or d.get("error") or d.get("raw") or str(d)
        raise AuthError(f"[Step 1: DeviceCode HTTP {status}] {detail}")
    _log(f"[1-DeviceCode] Success! user_code={d.get('user_code')} uri={d.get('verification_uri')}")
    return d  # user_code, verification_uri, device_code, expires_in, interval


def poll_device_flow(flow, cancel=None):
    cid = _client_id()
    interval = max(1, int(flow.get("interval", 5)))
    deadline = time.time() + int(flow.get("expires_in", 900))
    attempt = 0
    while time.time() < deadline:
        if _sleep(cancel, interval):
            _log("[2-PollToken] Cancelled by user.")
            raise AuthError("Sign-in cancelled.")
        attempt += 1
        status, d = _request(
            MS_TOKEN_URL,
            {
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": cid,
                "device_code": flow["device_code"],
            },
            form=True,
            step=f"2-PollToken#{attempt}",
        )
        if status == 200 and "access_token" in d:
            _log("[2-PollToken] Received MS access_token!")
            return d
        err = d.get("error")
        if err == "authorization_pending":
            continue
        if err == "slow_down":
            interval += 5
            _log(f"[2-PollToken] Slow down requested; new interval={interval}s")
            continue
        if err == "authorization_declined":
            raise AuthError("[Step 2: PollToken] Sign-in was declined.")
        if err in ("expired_token", "bad_verification_code"):
            raise AuthError("[Step 2: PollToken] The code expired. Try again.")
        detail = d.get("error_description") or err or d.get("raw") or str(d)
        raise AuthError(f"[Step 2: PollToken HTTP {status}] {detail}")
    raise AuthError("[Step 2: PollToken] The code expired (timeout). Try again.")


def _refresh_ms(refresh_token):
    status, d = _request(
        MS_TOKEN_URL,
        {
            "grant_type": "refresh_token",
            "client_id": _client_id(),
            "refresh_token": refresh_token,
            "scope": SCOPE,
        },
        form=True,
        step="RefreshMS",
    )
    if status != 200 or "access_token" not in d:
        detail = d.get("error_description") or d.get("error") or str(d)
        raise AuthError(f"[RefreshMS HTTP {status}] Saved sign-in expired: {detail}")
    return d


# ---------------------------------------------------------------- Xbox -> Minecraft
def _minecraft_login(ms_access_token):
    rps_prefix = "t=" if _client_id() == "00000000441cc96b" else "d="
    status, xbl = _request(
        XBL_URL,
        {
            "Properties": {
                "AuthMethod": "RPS",
                "SiteName": "user.auth.xboxlive.com",
                "RpsTicket": rps_prefix + ms_access_token,
            },
            "RelyingParty": "http://auth.xboxlive.com",
            "TokenType": "JWT",
        },
        step="3-XBL",
    )
    if status != 200 or "Token" not in xbl:
        raise AuthError(f"[Step 3: XBL HTTP {status}] Xbox Live sign-in failed: {xbl}")
    xbl_token = xbl["Token"]
    uhs = xbl["DisplayClaims"]["xui"][0]["uhs"]

    status, xsts = _request(
        XSTS_URL,
        {
            "Properties": {"SandboxId": "RETAIL", "UserTokens": [xbl_token]},
            "RelyingParty": "rp://api.minecraftservices.com/",
            "TokenType": "JWT",
        },
        step="4-XSTS",
    )
    if status != 200 or "Token" not in xsts:
        code = xsts.get("XErr")
        msg = XERR.get(code, f"Xbox rejected this account (XErr {code}, body={xsts}).")
        raise AuthError(f"[Step 4: XSTS HTTP {status}] {msg}")

    status, mc = _request(
        MC_LOGIN_URL,
        {"identityToken": f"XBL3.0 x={uhs};{xsts['Token']}"},
        step="5-MCLogin",
    )
    if status == 403:
        raise AuthError(
            '[Step 5: MCLogin HTTP 403] Minecraft rejected this client ID ("Invalid app registration").'
        )
    if status != 200 or "access_token" not in mc:
        raise AuthError(f"[Step 5: MCLogin HTTP {status}] Minecraft sign-in failed: {mc}")
    token = mc["access_token"]
    expires = time.time() + int(mc.get("expires_in", 86400)) - 120

    status, prof = _request(
        MC_PROFILE_URL,
        headers={"Authorization": f"Bearer {token}"},
        step="6-MCProfile",
    )
    if status == 404 or "id" not in prof:
        raise AuthError(f"[Step 6: MCProfile HTTP {status}] This Microsoft account doesn't own Minecraft: Java Edition.")
    if status != 200:
        raise AuthError(f"[Step 6: MCProfile HTTP {status}] Could not load profile: {prof}")
    _log(f"[6-MCProfile] Logged in as {prof['name']} ({prof['id']})")
    return {"name": prof["name"], "uuid": prof["id"], "mc_token": token, "mc_expires": expires}


# ---------------------------------------------------------------- saved account
def _store_path():
    if IS_WINDOWS:
        base = os.environ.get("APPDATA", os.path.expanduser("~"))
    else:
        base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    d = os.path.join(base, "CreeperLess-Launcher")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "account.json")


def _save(acc):
    path = _store_path()
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(acc, f)
    os.replace(tmp, path)
    _log(f"Saved account cache to {path}")


def load_saved():
    """Saved account (name, uuid, tokens) or None. Does not touch the network."""
    try:
        with open(_store_path(), encoding="utf-8") as f:
            acc = json.load(f)
    except (OSError, ValueError):
        return None
    if not acc.get("refresh_token") or not acc.get("name"):
        return None
    _state["acc"] = acc
    return acc


def sign_in(flow, cancel=None):
    ms = poll_device_flow(flow, cancel)
    acc = _minecraft_login(ms["access_token"])
    acc["refresh_token"] = ms.get("refresh_token", "")
    _save(acc)
    _state["acc"] = acc
    return acc


def ensure_valid():
    """Returns the account with a fresh Minecraft token, refreshing silently if needed."""
    acc = _state["acc"] or load_saved()
    if not acc:
        raise AuthError("Not signed in.")
    if acc.get("mc_token") and time.time() < acc.get("mc_expires", 0):
        return acc
    ms = _refresh_ms(acc["refresh_token"])
    fresh = _minecraft_login(ms["access_token"])
    fresh["refresh_token"] = ms.get("refresh_token") or acc["refresh_token"]
    _save(fresh)
    _state["acc"] = fresh
    return fresh


def sign_out():
    """Clears the cached account from memory and disk."""
    _state["acc"] = None
    try:
        os.remove(_store_path())
    except OSError:
        pass
