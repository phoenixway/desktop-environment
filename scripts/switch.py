#!/usr/bin/env python3
"""Offline swap of ordinary paths between two Hyprland installations."""
import argparse
import ctypes
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HOME = Path.home()
BASE = HOME / '.local/share/desktop-profiles'
UNITS = ['ambxst', 'ambxst-early-splash', 'ambxst-workspace-state']
WANTS = ['ambxst-workspace-state', 'hypr-persist', 'hypridle', 'ulauncher', 'vicinae']
USER = '.config/systemd/user/'
HOT = USER + 'default.target.wants/hypr-hotcorner.service'
PATHS = [
    '.config/hypr', '.config/ambxst', '.local/src/ambxst', '.local/bin/ambxst',
    '.local/bin/axctl', '.local/lib/ambxst-bootstrap', '.local/share/ambxst',
    '.local/state/ambxst', '.cache/ambxst', '.local/share/ambxst-notes',
    '.local/share/applications/ambxst-mod-handler.desktop',
    '.config/gtk-3.0/gtk.css', '.config/gtk-4.0/gtk.css',
    '.config/qt5ct/colors/ambxst.colors', '.config/qt6ct/colors/ambxst.colors',
    '.config/matugen', '.config/kitty/matugen.conf', '.config/waybar/colors.css',
    '.config/wofi/style.css', HOT, USER + 'graphical-session.target.wants/hyprshell.service',
    *[USER + name + suffix for name in UNITS for suffix in ('.service', '.service.d')],
    *[USER + 'hyprland-session.target.wants/' + name + '.service' for name in WANTS],
]


def sync_dir(path):
    fd = os.open(path, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def identity(path):
    try:
        st = path.lstat()
        return [st.st_dev, st.st_ino]
    except FileNotFoundError:
        return None


def move(src, dst):
    # Linux renameat2 with RENAME_NOREPLACE, including dangling links.
    rename = ctypes.CDLL(None, use_errno=True).renameat2
    if rename(-100, os.fsencode(src), -100, os.fsencode(dst), 1):
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(dst))
    sync_dir(src.parent)
    sync_dir(dst.parent)


class Store:
    def __init__(self, home, base, paths=PATHS):
        self.home, self.base, self.paths = home, base, paths

    def state(self):
        data = json.loads((self.base/'state.json').read_text())
        if data['active'] not in ('fork', 'clean'):
            raise RuntimeError('Invalid profile state')
        return data

    def save(self, data):
        with tempfile.NamedTemporaryFile(dir=self.base, mode='w', delete=False) as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, self.base/'state.json')
        sync_dir(self.base)

    def plan(self, target):
        state = self.state()
        active = state['active']
        if 'pending' in state:
            raise RuntimeError('Interrupted switch. Run desktop-profile recover from a TTY.')
        if target not in ('fork', 'clean') or target == active:
            raise RuntimeError('Choose the other profile')
        changes = {}
        for rel in self.paths:
            live, saved, incoming = self.home/rel, self.base/active/rel, self.base/target/rel
            for p in (live, saved, incoming):
                if p.parent.resolve() != p.parent:
                    raise RuntimeError(f'Unexpected parent symlink: {p.parent}')
            if identity(saved):
                raise RuntimeError(f'Occupied backup path: {saved}')
            old, new = identity(live), identity(incoming)
            if old or new:
                changes[rel] = [old, new]
        return dict(active=active, pending=target, changes=changes)

    def switch(self, target, refresh=lambda: None):
        journal = self.plan(target)
        for rel in journal['changes']:
            for root in (self.base/journal['active'], self.home):
                parent = (root/rel).parent
                parent.mkdir(parents=True, exist_ok=True)
                if parent.stat().st_dev != self.base.stat().st_dev:
                    raise RuntimeError(f'Different filesystem: {parent}')
        self.save(journal)
        try:
            for rel, (old, new) in journal['changes'].items():
                live = self.home/rel
                incoming = self.base/target/rel
                if [identity(live), identity(incoming)] != [old, new]:
                    raise RuntimeError(f'Changed during switch: {rel}')
                if old:
                    move(live, self.base/journal['active']/rel)
                if new:
                    move(incoming, live)
            refresh()
            self.save({'active': target})
        except Exception:
            self.recover()
            raise

    def recover(self):
        journal = self.state()
        if 'pending' not in journal:
            return
        active, target = journal['active'], journal['pending']
        if {active, target} != {'fork', 'clean'}:
            raise RuntimeError('Invalid recovery journal')
        for rel, (old, new) in reversed(journal['changes'].items()):
            if rel not in self.paths:
                raise RuntimeError(f'Unexpected recovery path: {rel}')
            live, saved, incoming = self.home/rel, self.base/active/rel, self.base/target/rel
            if new and identity(live) == new and not identity(incoming):
                move(live, incoming)
            if old and identity(saved) == old and not identity(live):
                move(saved, live)
            if [identity(live), identity(saved), identity(incoming)] != [old, None, new]:
                raise RuntimeError(f'Unexpected files at {rel}. Inspect before recovery.')
        self.save({'active': active})


def check_types(types, *, require_tty=True):
    if require_tty and 'tty' not in types:
        raise RuntimeError('Log out of the graphical session and use a text console (TTY).')
    if not set(types) <= {'tty', 'unspecified', 'manager'}:
        raise RuntimeError('A graphical or unrecognized session is still present.')


def output(*args):
    return subprocess.check_output(args, text=True, timeout=15).strip()


def sessions():
    uid = str(os.getuid())
    ids = output('loginctl', 'show-user', uid, '-p', 'Sessions', '--value').split()
    return {sid: output('loginctl', 'show-session', sid, '-p', 'Type', '--value') for sid in ids}


def processes_running(pattern):
    return subprocess.run(['pgrep', '-u', str(os.getuid()), '-x', pattern],
                          stdout=subprocess.DEVNULL).returncode != 1


def offline(*, require_tty=True, login_session=None, allow_shell=False):
    current = sessions()
    if login_session is not None:
        if current.pop(login_session, None) != 'wayland':
            raise RuntimeError('The incoming Wayland session could not be verified.')
    check_types(current.values(), require_tty=require_tty)
    watched = 'Hyprland|start-hyprland'
    if not allow_shell:
        watched += '|ambxst|axctl'
    if processes_running(watched):
        raise RuntimeError('Hyprland, Ambxst or axctl is still running. Check user services.')
    output('systemctl', '--user', 'show', '-p', 'Version', '--value')


def check_profile(root, name):
    for path in ['.config/hypr/hyprland.lua', '.local/src/ambxst/shell.qml',
                 '.local/share/ambxst/shell_repo']:
        if not (root/path).is_file():
            raise RuntimeError(f'{name} missing {path}')
    for exe in ['ambxst', 'axctl']:
        candidates = [root/'.local/bin'/exe]
        if name == 'clean':
            candidates += [Path('/usr/local/bin')/exe, root/'.local/lib/ambxst-bootstrap'/exe]
        if not any(p.is_file() and os.access(p, os.X_OK) for p in candidates):
            raise RuntimeError(f'{name} missing {exe}')


def refresh():
    subprocess.run(['systemctl', '--user', 'daemon-reload'], check=True)
    if (HOME/HOT).is_symlink():
        subprocess.run(['systemctl', '--user', 'start', 'hypr-hotcorner.service'], check=True)


def stop_hotcorner():
    subprocess.run(['systemctl', '--user', 'stop', 'hypr-hotcorner.service'], check=True)


def apply_profile(store, target, *, require_tty=True, login_session=None):
    options = dict(require_tty=require_tty, login_session=login_session)
    offline(**options)
    stop_hotcorner()
    try:
        offline(**options)
        store.switch(target, refresh)
    except Exception:
        if 'pending' not in store.state():
            refresh()
        raise
    print('Active:', target, '— log in to Hyprland.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='status', choices=['status','clean','fork','recover'])
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    store = Store(HOME, BASE)
    with (BASE/'switch.lock').open('a') as lock:
        read_only = args.action == 'status' or args.dry_run
        fcntl.flock(lock, (fcntl.LOCK_SH if read_only else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        state = store.state()
        if args.action == 'status':
            print('Active:', state['active'] if 'pending' not in state else 'interrupted, use recover')
            print('Storage:', BASE)
            return
        if args.action == 'recover':
            if 'pending' not in state:
                print('No interrupted switch.')
                return
            if args.dry_run:
                print('Will restore', state['active'])
                return
            offline()
            stop_hotcorner()
            store.recover()
            refresh()
            return
        if args.action == state['active'] and 'pending' not in state:
            print('Already active:', args.action)
            return
        plan = store.plan(args.action)
        check_profile(BASE/args.action, args.action)
        print(f"{state['active']} -> {args.action} ({len(plan['changes'])} paths)")
        if args.dry_run:
            for rel, (old, new) in plan['changes'].items():
                print('save' if old else '    ', 'restore' if new else '       ', rel)
            return
        apply_profile(store, args.action)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(f'desktop-profile: {error}')
