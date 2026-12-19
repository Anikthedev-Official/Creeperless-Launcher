import atexit
import io
import json
import os
import shutil
import sys
import time
import tkinter as tk
import traceback
import uuid
from contextlib import redirect_stderr, redirect_stdout

import customtkinter as ctk

import utils.configutils.configutil as config_util
from helpers import java_helper, ms_auth
from helpers.dropdown import DropDown
from helpers.theme import (
    BG_PANEL, BG_CARD, BG_INPUT, FG_TEXT, FG_MUTED, HEADER_FG, BORDER, CONSOLE_BG,
    ACCENT, ACCENT_HOVER, ACCENT_FG, PLAY_GREEN, PLAY_GREEN_HOVER, PLAY_FG,
    STOP_RED, STOP_RED_HOVER
)

# =============================================================== snapshot / restore
_state = {"active": False}


def _backup_dir():
    return os.path.join(config_util.config_dir(), "sandbox_backup")


def _tracked(app=None):
    mc = app.cfg["mc_dir"] if app else config_util.get_mc_dir()
    return [config_util.CONFIG_FILE, ms_auth._store_path(), os.path.join(mc, "launcher_profiles.json")]


def start(app):
    """Back up the files once per session. restore() puts them back."""
    if _state["active"]:
        return
    d = _backup_dir()
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    if not sys.platform.startswith("win"):
        os.chmod(d, 0o700)                      # the backup holds a copy of account.json
    manifest = {"pid": os.getpid(), "files": {}}
    for i, path in enumerate(_tracked(app)):
        if os.path.isfile(path):
            name = f"{i}.bak"
            shutil.copy2(path, os.path.join(d, name))
            manifest["files"][path] = name
        else:
            manifest["files"][path] = None      # did not exist: delete it again on restore
    with open(os.path.join(d, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f)
    _state["active"] = True
    atexit.register(restore)


def restore():
    d = _backup_dir()
    mf = os.path.join(d, "manifest.json")
    if not os.path.isfile(mf):
        _state["active"] = False
        return False
    try:
        with open(mf, encoding="utf-8") as f:
            manifest = json.load(f)
    except (OSError, ValueError):
        shutil.rmtree(d, ignore_errors=True)
        _state["active"] = False
        return False
    for path, name in manifest.get("files", {}).items():
        try:
            if name:
                tmp = path + ".sbx"
                shutil.copy2(os.path.join(d, name), tmp)
                os.replace(tmp, path)
            elif os.path.exists(path):
                os.remove(path)
        except OSError:
            pass
    shutil.rmtree(d, ignore_errors=True)
    _state["active"] = False
    return True


def _alive(pid):
    if sys.platform.startswith("win"):
        try:
            import ctypes
            h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if h:
                ctypes.windll.kernel32.CloseHandle(h)
                return True
        except Exception:
            pass
        return False
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def recover_if_needed():
    """Call at startup: if a sandbox session died without restoring, put the files back."""
    mf = os.path.join(_backup_dir(), "manifest.json")
    if not os.path.isfile(mf):
        return
    try:
        with open(mf, encoding="utf-8") as f:
            pid = json.load(f).get("pid")
    except (OSError, ValueError):
        pid = None
    if pid and pid != os.getpid() and _alive(pid):
        return                                  # another launcher is in sandbox mode right now
    restore()


# =============================================================== code patches (memory only)
_patches = []


def patch(target, name):
    """Decorator: replace target.name. Your function gets the original as its first argument.

        @patch(Dock, "set_status")
        def new(orig, self, text):
            orig(self, "[patched] " + text)
    """
    original = getattr(target, name)
    had = name in getattr(target, "__dict__", {})

    def deco(fn):
        _patches.append((target, name, original, had))
        setattr(target, name, lambda *a, **k: fn(original, *a, **k))
        return fn
    return deco


def revert_patches():
    n = 0
    while _patches:
        target, name, original, had = _patches.pop()
        try:
            if had:
                setattr(target, name, original)
            else:
                delattr(target, name)
        except Exception:
            pass
        n += 1
    return n


# =============================================================== small ui helpers
def _label(parent, text, muted=False, bold=False):
    return ctk.CTkLabel(
        parent, text=text, text_color=FG_MUTED if muted else FG_TEXT, anchor="w", justify="left",
        font=("Sans", 12, "bold" if bold else "normal")
    )


def _entry(parent, var=None, width=None, placeholder=""):
    kw = {"width": width} if width else {}
    return ctk.CTkEntry(
        parent, textvariable=var, height=32, corner_radius=8, border_width=0,
        fg_color=BG_INPUT, text_color=FG_TEXT, font=("Monospace", 12),
        placeholder_text=placeholder, **kw
    )


def _btn(parent, text, cmd, danger=False, width=130):
    return ctk.CTkButton(
        parent, text=text, command=cmd, width=width, height=32, corner_radius=8,
        fg_color=STOP_RED if danger else BG_INPUT, hover_color=STOP_RED_HOVER if danger else BORDER,
        text_color="#ffffff" if danger else FG_TEXT, font=("Sans", 12, "bold")
    )


def _row(parent, pady=4):
    r = ctk.CTkFrame(parent, fg_color="transparent", corner_radius=0)
    r.pack(fill="x", pady=pady)
    return r


def _widget_alive(w):
    try:
        return bool(w.winfo_exists())
    except Exception:
        return False


# =============================================================== the window
class SandboxWindow(ctk.CTkToplevel):
    _inst = None

    @classmethod
    def show(cls, app):
        if cls._inst is not None and _widget_alive(cls._inst):
            cls._inst.lift()
            return
        start(app)
        cls._inst = cls(app)

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("CreeperLess Sandbox")
        self.geometry("780x680")
        self.minsize(660, 560)
        self.configure(fg_color=BG_PANEL)
        self.ns = self._namespace()

        banner = ctk.CTkFrame(self, fg_color="#5a1d1d", corner_radius=8)
        banner.pack(fill="x", padx=12, pady=(12, 6))
        ctk.CTkLabel(banner, text="SANDBOX  |  nothing here is permanent", text_color="#ffffff",
                     font=("Sans", 13, "bold")).pack(anchor="w", padx=12, pady=(8, 0))
        ctk.CTkLabel(
            banner, justify="left", wraplength=720, text_color="#f3d6d6", font=("Sans", 11),
            text="Changes live in this running launcher only. Your config, profiles and account files "
                 "were backed up when this window opened and are put back when the launcher closes "
                 "(or press Restore). Patches in the Code tab vanish on restart."
        ).pack(anchor="w", padx=12, pady=(2, 6))
        br = ctk.CTkFrame(banner, fg_color="transparent")
        br.pack(anchor="w", padx=10, pady=(0, 8))
        _btn(br, "Restore files now", self._restore_now, width=150).pack(side="left", padx=(0, 6))
        _btn(br, "Restart launcher (full reset)", self._restart, danger=True, width=200).pack(side="left")

        tv = ctk.CTkTabview(
            self, fg_color=BG_CARD, text_color=FG_TEXT,
            segmented_button_selected_color=ACCENT, segmented_button_selected_hover_color=ACCENT_HOVER,
            segmented_button_unselected_color=BG_INPUT, segmented_button_unselected_hover_color=BORDER
        )
        tv.pack(fill="both", expand=True, padx=12, pady=(0, 6))
        self._build_profiles(tv.add("Profiles"))
        self._build_login(tv.add("Fake login"))
        self._build_tabs(tv.add("Tabs"))
        self._build_values(tv.add("Values"))
        self._build_code(tv.add("Code"))

        self.status = ctk.CTkLabel(self, text="Ready.", text_color=FG_MUTED, anchor="w", font=("Sans", 11))
        self.status.pack(fill="x", padx=14, pady=(0, 8))
        self.after(250, self.lift)

    def _say(self, msg):
        self.status.configure(text=msg)

    def _namespace(self):
        from helpers.app import MCLauncherGUI
        from helpers.dock import Dock
        app = self.app
        return {
            "app": app, "cfg": app.cfg, "ms_auth": ms_auth, "java_helper": java_helper,
            "config_util": config_util, "ctk": ctk, "tk": tk, "os": os, "sys": sys,
            "MCLauncherGUI": MCLauncherGUI, "Dock": Dock, "patch": patch, "revert_patches": revert_patches,
        }

    # ---------------- reset buttons ----------------
    def _restore_now(self):
        app = self.app
        restore()
        start(app)                              # keep protecting the rest of this session
        try:
            app.cfg.clear()
            app.cfg.update(config_util.load_launcher_config())
            saved = ms_auth.load_saved()
            if not saved:
                ms_auth._state["acc"] = None
            app.ms_signed_in = bool(saved)
            app.dock.set_account(saved["name"] if saved else None)
            app.profiles_tab.refresh()
            app.refresh_installed()
            self._load_profiles()
            self._say("Files restored and reloaded. Patches and destroyed tabs stay until you restart.")
        except Exception as e:
            self._say(f"Files restored, but refreshing the UI failed: {e}")

    def _restart(self):
        restore()
        os.execv(sys.executable, [sys.executable] + sys.argv)

    # ---------------- Profiles ----------------
    def _build_profiles(self, f):
        _label(f, "Rename a profile (shows in Installations)", bold=True).pack(anchor="w", pady=(8, 2))
        self._pmap = {}
        r = _row(f)
        self.prof_var = tk.StringVar()
        self.prof_dd = DropDown(r, self.prof_var, values=[], command=self._prof_picked)
        self.prof_dd.configure(width=420)
        self.prof_dd.pack(side="left", padx=(0, 6))
        _btn(r, "Reload list", self._load_profiles, width=110).pack(side="left")
        self.name_var = tk.StringVar()
        r = _row(f)
        _entry(r, self.name_var, placeholder="new name").pack(side="left", fill="x", expand=True, padx=(0, 6))
        _btn(r, "Rename", self._rename, width=100).pack(side="left")

        _label(f, "Add a fake profile", bold=True).pack(anchor="w", pady=(16, 2))
        r = _row(f)
        self.fake_name = tk.StringVar(value="Fake Install")
        self.fake_ver = tk.StringVar(value="1.99.9")
        _entry(r, self.fake_name, width=260, placeholder="name").pack(side="left", padx=(0, 6))
        _entry(r, self.fake_ver, width=140, placeholder="version id").pack(side="left", padx=(0, 6))
        _btn(r, "Add", self._add_profile, width=100).pack(side="left")
        self._load_profiles()

    def _mc(self):
        return self.app.cfg["mc_dir"]

    def _load_profiles(self):
        data = config_util.load_launcher_profiles(self._mc())
        self._pmap = {}
        for key, p in data.get("profiles", {}).items():
            label = f"{p.get('name') or '(no name)'}   [{p.get('lastVersionId', '?')}]   {key[:6]}"
            self._pmap[label] = key
        labels = list(self._pmap)
        self.prof_dd.configure(values=labels)
        if labels and self.prof_var.get() not in self._pmap:
            self.prof_var.set(labels[0])
        return data

    def _prof_picked(self, label):
        key = self._pmap.get(label)
        data = config_util.load_launcher_profiles(self._mc())
        if key in data.get("profiles", {}):
            self.name_var.set(data["profiles"][key].get("name", ""))

    def _after_profiles(self, msg):
        try:
            self.app.profiles_tab.refresh()
            self.app.refresh_installed()
        except Exception as e:
            msg += f"  (UI refresh failed: {e})"
        self._load_profiles()
        self._say(msg)

    def _rename(self):
        key = self._pmap.get(self.prof_var.get())
        new = self.name_var.get().strip()
        if not key or not new:
            self._say("Pick a profile and type a new name first.")
            return
        data = config_util.load_launcher_profiles(self._mc())
        data["profiles"][key]["name"] = new
        config_util.save_launcher_profiles(data, self._mc())
        self._after_profiles(f"Renamed to {new!r}.")

    def _add_profile(self):
        name, ver = self.fake_name.get().strip(), self.fake_ver.get().strip()
        if not name or not ver:
            self._say("Give the fake profile a name and a version id.")
            return
        now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        data = config_util.load_launcher_profiles(self._mc())
        data["profiles"][uuid.uuid4().hex] = {
            "name": name, "lastVersionId": ver, "type": "custom",
            "icon": "Grass", "created": now, "lastUsed": now,
        }
        config_util.save_launcher_profiles(data, self._mc())
        self._after_profiles(f"Added fake profile {name!r} ({ver}).")

    # ---------------- Fake login ----------------
    def _build_login(self, f):
        _label(f, "Pretend to be signed in with Microsoft (no network, nothing saved)", bold=True).pack(anchor="w", pady=(8, 2))
        _label(f, "PLAY will pass this fake name and token to the game. Real servers will reject it.", muted=True).pack(anchor="w")
        self.fl_name = tk.StringVar(value="FakePlayer")
        self.fl_uuid = tk.StringVar(value=uuid.uuid4().hex)
        r = _row(f, 8)
        _entry(r, self.fl_name, width=220, placeholder="name").pack(side="left", padx=(0, 6))
        _entry(r, self.fl_uuid, width=300, placeholder="uuid").pack(side="left")
        r = _row(f)
        _btn(r, "Fake sign in", self._fake_in, width=130).pack(side="left", padx=(0, 6))
        _btn(r, "Fake sign out", self._fake_out, width=130).pack(side="left", padx=(0, 6))
        _btn(r, "Expire token", self._expire, width=130).pack(side="left")
        _label(f, "UI tests", bold=True).pack(anchor="w", pady=(16, 2))
        r = _row(f)
        _btn(r, "Show error popup", lambda: self.app._ms_failed("Test error from the sandbox."), width=160).pack(side="left", padx=(0, 6))
        _btn(r, "Set status text", lambda: self.app.dock.set_status("Sandbox status test"), width=160).pack(side="left")

    def _fake_in(self):
        app = self.app
        name = self.fl_name.get().strip() or "FakePlayer"
        uid = (self.fl_uuid.get().strip() or uuid.uuid4().hex).replace("-", "")
        ms_auth._state["acc"] = {
            "name": name, "uuid": uid, "mc_token": "fake-token",
            "mc_expires": time.time() + 86400, "refresh_token": "fake",
        }
        app.ms_signed_in = True
        app.dock.set_account(name)
        self._say(f"Fake sign-in active as {name}.")

    def _fake_out(self):
        app = self.app
        ms_auth._state["acc"] = None            # not ms_auth.sign_out(): that would delete the real file
        app.ms_signed_in = False
        app.dock.set_account(None)
        self._say("Signed out (in memory only).")

    def _expire(self):
        acc = ms_auth._state.get("acc")
        if not acc:
            self._say("Not signed in.")
            return
        acc["mc_expires"] = 0
        self._say("Token expired. The next PLAY will try to refresh it (a fake one will fail).")

    # ---------------- Tabs ----------------
    def _build_tabs(self, f):
        _label(f, "Destroy a tab: its button and widgets are removed from this session.", bold=True).pack(anchor="w", pady=(8, 2))
        _label(f, "Code that still uses it may print errors. That's the point. Restart brings everything back.", muted=True).pack(anchor="w")
        self.tabs_box = ctk.CTkFrame(f, fg_color="transparent", corner_radius=0)
        self.tabs_box.pack(fill="x", pady=8)
        _btn(f, "Reload list", self._refresh_tabs, width=110).pack(anchor="w")
        self._refresh_tabs()

    def _refresh_tabs(self):
        for w in self.tabs_box.winfo_children():
            w.destroy()
        app = self.app
        ids = []
        if _widget_alive(app.news_tab):
            ids.append("news")
        ids += [t for t in app.tabs if _widget_alive(app.tabs[t])]
        if not ids:
            _label(self.tabs_box, "No tabs left.", muted=True).pack(anchor="w")
        for tid in ids:
            r = _row(self.tabs_box, 2)
            _label(r, tid, bold=True).pack(side="left", padx=(0, 12))
            _btn(r, "Destroy", lambda t=tid: self._destroy_tab(t), danger=True, width=100).pack(side="left")

    def _destroy_tab(self, tid):
        app = self.app
        try:
            tab = app.news_tab if tid == "news" else app.tabs.pop(tid, None)
            if app.active_tab == tid:
                app._hide_panel()
            btn = app.nav_buttons.pop(tid, None)
            if btn is not None:
                btn.destroy()
            if tab is not None:
                tab.destroy()
            self._say(f"Destroyed the {tid!r} tab.")
        except Exception as e:
            self._say(f"Destroy failed: {e}")
        self._refresh_tabs()

    # ---------------- Values ----------------
    def _build_values(self, f):
        _label(f, "Change a value in app.cfg (this session only)", bold=True).pack(anchor="w", pady=(8, 2))
        r = _row(f)
        self.key_var = tk.StringVar()
        _entry(r, self.key_var, width=240, placeholder="key").pack(side="left", padx=(0, 6))
        self.pick_var = tk.StringVar()
        dd = DropDown(r, self.pick_var, values=sorted(self.app.cfg), command=self._key_picked)
        dd.configure(width=220)
        dd.pack(side="left")
        self.val_var = tk.StringVar()
        _entry(f, self.val_var, placeholder='value, e.g.  0.8   true   "text"   ["a","b"]').pack(fill="x", pady=6)
        _btn(f, "Apply", self._apply_value, width=100).pack(anchor="w")
        _label(f, "Applies at once for: opacity, show_snapshots, username. Others take effect where the code reads them.",
               muted=True).pack(anchor="w", pady=(10, 0))

    def _key_picked(self, key):
        self.key_var.set(key)
        self.val_var.set(json.dumps(self.app.cfg.get(key)))

    def _apply_value(self):
        app = self.app
        key = self.key_var.get().strip()
        if not key:
            self._say("Type or pick a key first.")
            return
        raw = self.val_var.get()
        try:
            val = json.loads(raw)
        except ValueError:
            val = raw
        app.cfg[key] = val
        try:
            if key == "opacity":
                app.apply_opacity(val)
            elif key == "show_snapshots":
                app._update_remote_dropdown()
            elif key == "username" and not app.ms_signed_in:
                app.dock.user_var.set(str(val))
        except Exception as e:
            self._say(f"{key} = {val!r} (set, but applying it failed: {e})")
            return
        self._say(f"{key} = {val!r}")

    # ---------------- Code ----------------
    def _build_code(self, f):
        _label(f, "Run Python in this launcher. Revert patches or restart to undo.", bold=True).pack(anchor="w", pady=(8, 2))
        self.code = ctk.CTkTextbox(
            f, height=210, fg_color=CONSOLE_BG, text_color=FG_TEXT, font=("Monospace", 12),
            corner_radius=8, border_width=1, border_color=BORDER, wrap="none"
        )
        self.code.pack(fill="both", expand=True)
        self.code.insert("1.0", (
            "# Names available: app, cfg, ms_auth, java_helper, config_util, ctk, tk, os, sys,\n"
            "#                  MCLauncherGUI, Dock, patch, revert_patches\n"
            "#\n"
            "# Example: every dock status message gets a prefix\n"
            "@patch(Dock, \"set_status\")\n"
            "def new_set_status(orig, self, text):\n"
            "    orig(self, \"[patched] \" + text)\n"
            "\n"
            "app.dock.set_status(\"hello\")\n"
        ))
        r = _row(f, 6)
        _btn(r, "Run", self._run_code, width=90).pack(side="left", padx=(0, 6))
        _btn(r, "Revert patches", self._revert, width=140).pack(side="left", padx=(0, 6))
        _btn(r, "Clear output", self._clear_out, width=120).pack(side="left")
        self.out = ctk.CTkTextbox(
            f, height=110, fg_color=CONSOLE_BG, text_color=FG_MUTED, font=("Monospace", 11),
            corner_radius=8, border_width=1, border_color=BORDER, wrap="word"
        )
        self.out.pack(fill="x")
        self.out.configure(state="disabled")

    def _out(self, text):
        self.out.configure(state="normal")
        self.out.insert("end", text + "\n")
        self.out.see("end")
        self.out.configure(state="disabled")

    def _clear_out(self):
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        self.out.configure(state="disabled")

    def _run_code(self):
        code = self.code.get("1.0", "end")
        buf = io.StringIO()
        err = ""
        try:
            with redirect_stdout(buf), redirect_stderr(buf):
                exec(compile(code, "<sandbox>", "exec"), self.ns)
        except Exception:
            err = traceback.format_exc().rstrip()
        text = buf.getvalue().rstrip()
        self._out("\n".join(x for x in (text, err) if x) or "(ran, no output)")

    def _revert(self):
        self._out(f"Reverted {revert_patches()} patch(es).")