#!/usr/bin/env python3
"""Choose the desktop profile for the next Hyprland login."""
import argparse
import fcntl
import os
import subprocess
import sys

from switch import BASE, HOME, UNITS, Store, apply_profile, check_profile, offline, output, sync_dir

LOCAL_ERRORS = (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError)


def queued(store):
    path = store.base / 'next-profile'
    return path.read_text().strip() if path.exists() else None


def cancel(store):
    (store.base / 'next-profile').unlink(missing_ok=True)
    sync_dir(store.base)


def schedule(store, target):
    state = store.state()
    if 'pending' in state:
        raise RuntimeError('Interrupted switch. Run desktop-profile recover from a TTY.')
    if target == state['active']:
        cancel(store)
        print(f'{target} is already active. No change queued.')
        return
    store.plan(target)
    check_profile(store.base / target, target)
    temporary = store.base / 'next-profile.tmp'
    with temporary.open('w') as file:
        file.write(target + '\n')
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, store.base / 'next-profile')
    sync_dir(store.base)
    print(f'Next Hyprland login: {target}. The current session is still running.')


def apply_at_login(store, sid):
    state = store.state()
    if 'pending' in state:
        raise RuntimeError('Interrupted switch. Run desktop-profile recover from a TTY.')
    target = queued(store)
    if target is None:
        return
    if target == state['active']:
        cancel(store)
        return
    store.plan(target)
    check_profile(store.base / target, target)
    if not sid or output('loginctl', 'show-session', sid, '-p', 'Service', '--value') not in {
        'sddm', 'sddm-autologin',
    }:
        raise RuntimeError('Could not verify the incoming SDDM session.')
    offline(require_tty=False, login_session=sid, allow_shell=True)
    # Clear any old profile services that could otherwise restart during the move.
    for name in UNITS:
        unit = name + '.service'
        if output('systemctl', '--user', 'show', '-p', 'LoadState', '--value', unit) == 'loaded':
            output('systemctl', '--user', 'stop', unit)
    apply_profile(store, target, require_tty=False, login_session=sid)
    cancel(store)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', nargs='?', default='status',
                        choices=['clean', 'fork', 'status', 'cancel', 'apply-at-login'])
    args = parser.parse_args()
    store = Store(HOME, BASE)
    with (BASE / 'switch.lock').open('a') as lock:
        flags = fcntl.LOCK_SH if args.action == 'status' else fcntl.LOCK_EX
        fcntl.flock(lock, flags | fcntl.LOCK_NB)
        if args.action == 'status':
            state = store.state()
            print('Active:', state['active'] if 'pending' not in state else 'interrupted')
            print('Next Hyprland login:', queued(store) or 'no change')
        elif args.action == 'cancel':
            cancel(store)
            print('Scheduled change cancelled.')
        elif args.action == 'apply-at-login':
            try:
                apply_at_login(store, os.environ.get('XDG_SESSION_ID'))
            except LOCAL_ERRORS as error:
                if 'pending' in store.state():
                    raise
                print(f'desktopprofile: queued change deferred: {error}', file=sys.stderr)
        else:
            schedule(store, args.action)


if __name__ == '__main__':
    try:
        main()
    except LOCAL_ERRORS as error:
        sys.exit(f'desktopprofile: {error}')
