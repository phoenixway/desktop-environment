#!/usr/bin/env python3
"""Request a desktop profile change from the active Hyprland session."""
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import time

from switch import BASE, HOME, UNITS, Store, apply_profile, check_profile, check_types
from switch import output, processes_running, sessions

UNIT = 'desktop-profile-switch.service'
NAMES = {'fork': 'Старий форк', 'clean': 'Чистий Ambxst'}
LOCAL_ERRORS = (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError)


def dialog(kind, message, *options):
    return subprocess.run([
        'zenity', kind, '--title=Профіль десктопу', '--no-markup',
        f'--text={message}', '--width=460', *options,
    ]).returncode


def graphical_sessions(current):
    return {sid for sid, kind in current.items() if kind in {'wayland', 'x11', 'mir'}}


def gui():
    store = Store(HOME, BASE)
    state = store.state()
    active = state['active']
    target = 'clean' if active == 'fork' else 'fork'
    store.plan(target)
    check_profile(BASE / target, target)
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE')
    current = graphical_sessions(sessions())
    if not signature or len(current) != 1:
        raise RuntimeError('Для переходу потрібна одна відкрита сесія Hyprland.')
    sid = current.pop()
    message = (
        f'Поточний профіль — {NAMES[active]}.\n'
        f'Після виходу буде підготовлено профіль «{NAMES[target]}».\n\n'
        'Збережіть роботу перед підтвердженням. На екрані входу зачекайте '
        'кілька секунд, а потім увійдіть у звичайний Hyprland.'
    )
    answer = dialog('--question', message, '--default-cancel',
                    '--ok-label=Вийти й перемкнути', '--cancel-label=Скасувати')
    if answer == 1:
        return
    if answer != 0:
        raise RuntimeError('Не вдалося відкрити діалог Zenity.')
    output('systemd-run', '--user', '--collect', f'--unit={UNIT}', '--property=Type=exec',
           f'--setenv=HYPRLAND_INSTANCE_SIGNATURE={signature}',
           sys.executable, str(Path(__file__).resolve()), '--worker', target, sid)


def wait_for_logout(sid):
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        try:
            current = sessions()
        except subprocess.CalledProcessError:
            # A session can disappear between the two logind queries.
            time.sleep(0.25)
            continue
        if graphical_sessions(current) - {sid}:
            raise RuntimeError('Another graphical session started. Retry from the desktop menu.')
        if sid not in current:
            check_types(current.values(), require_tty=False)
            if not processes_running('Hyprland|start-hyprland'):
                return
        time.sleep(0.25)
    raise RuntimeError('Timed out waiting for Hyprland to exit.')


def worker(target, sid):
    store = Store(HOME, BASE)
    with (BASE / 'switch.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        store.plan(target)
        check_profile(BASE / target, target)
        if graphical_sessions(sessions()) != {sid}:
            raise RuntimeError('The original graphical session is no longer the only session.')
        reply = output('hyprctl', 'dispatch', 'hl.dsp.exit()')
        if reply != 'ok':
            raise RuntimeError(f'Hyprland did not accept logout: {reply}')
        wait_for_logout(sid)
        # The old fork may still have services in the user manager after logout.
        for name in UNITS:
            unit = name + '.service'
            if output('systemctl', '--user', 'show', '-p', 'LoadState', '--value', unit) == 'loaded':
                check_types(sessions().values(), require_tty=False)
                output('systemctl', '--user', 'stop', unit)
        apply_profile(store, target, require_tty=False)


if __name__ == '__main__':
    background = len(sys.argv) > 1
    try:
        if background:
            if len(sys.argv) != 4 or sys.argv[1] != '--worker':
                sys.exit('Invalid arguments')
            worker(sys.argv[2], sys.argv[3])
        else:
            gui()
    except LOCAL_ERRORS as error:
        if not background:
            dialog('--error', str(error))
        sys.exit(str(error))
