"""EISY Health: read-only system checks, published on the controller node."""
import datetime
import os
import re
import subprocess
import threading
import time

import udi_interface

import health_checks as checks
import health_nodes
import wordbook

LOGGER = udi_interface.LOGGER
HERE = os.path.dirname(os.path.abspath(__file__))
TS = re.compile(r'^\w{3} (\d{4})/(\d\d)/(\d\d) (\d\d):(\d\d):(\d\d) (AM|PM)\t')
LAST = re.compile(r'^(boot time|shutdown time)\s+\w{3} (\w{3})\s+(\d+) (\d{4}) (\d\d):(\d\d)')
# the eisy writes this file every time a System backup is made
BACKUP = '/var/eisyui/eisy-backup'
SERVICES = (('IoX', 'isy-freebsd-x64'), ('UDX', 'udx-freebsd-x64'),
            ('PG3x', '@universaldevices/pg3x/bin/pg3.js'), ('eisy-ui', 'dist/server/index.js'))
ERROR_EVERY = 900
# main node values that come from the hardware or system; not every EISY model has them all
HARDWARE = ('GV0', 'GV1', 'GV2', 'GV3', 'GV4', 'GV5', 'GV8', 'GV9', 'GV12', 'GV14', 'GV15', 'GV16')
LOCK = threading.Lock()


def _run(args, t=10):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=t).stdout
    except Exception:
        return ''


def _int(p, key, default):
    try:
        return int(float((p or {}).get(key, default)))
    except Exception:
        return default


def _sysctl(name):
    try:
        return int(_run(['sysctl', '-n', name]).strip())
    except ValueError:
        return None


def count_errors(text, now):
    """Program load errors and queue-full lines in the last hour. None if this is not the log."""
    prog = que = 0
    matched = False
    for line in text.split('\n'):
        m = TS.match(line)
        if not m:
            continue
        matched = True
        y, mo, d, h, mi, s, ap = m.groups()
        h = int(h) % 12 + (12 if ap == 'PM' else 0)
        try:
            t = datetime.datetime(int(y), int(mo), int(d), h, int(mi), int(s))
        except ValueError:
            continue
        if (now - t).total_seconds() > 3600:
            continue
        if '\t-7121\t' in line or '\t-7123\t' in line:
            prog += 1
        elif 'Queue(s) Full' in line or 'Queue Full' in line:
            que += 1
    if not matched and text.strip():
        return None
    return prog, que


def plug_on_since(host):
    """When a Kasa smart plug (local protocol, no sign-in) was last switched on; None if it cannot be read."""
    import json
    import socket
    import struct
    def scramble(text):
        key, out = 171, bytearray()
        for ch in text.encode():
            key ^= ch
            out.append(key)
        return struct.pack('>I', len(text)) + bytes(out)
    try:
        with socket.create_connection((host, 9999), timeout=3) as s:
            s.settimeout(3)
            s.sendall(scramble('{"system":{"get_sysinfo":{}}}'))
            data = b''
            while len(data) < 4 or len(data) < struct.unpack('>I', data[:4])[0] + 4:
                more = s.recv(4096)
                if not more:
                    break
                data += more
        key, text = 171, []
        for ch in data[4:]:
            text.append(chr(key ^ ch))
            key = ch
        info = json.loads(''.join(text))['system']['get_sysinfo']
        if info.get('relay_state') != 1 or not info.get('on_time'):
            return None
        return datetime.datetime.now() - datetime.timedelta(seconds=int(info['on_time']))
    except Exception as ex:
        LOGGER.warning('EISY Health: power plug not read: %s', ex)
        return None


def restarts(text, now, plug=None):
    """From `last -y`: (0 normal / 1 unexpected / 2 unknown, boots in the last 7 days).
    plug: optional function returning when the eisy's power plug was switched on. A boot a moment
    after the plug came on is a power cycle done on purpose, so it counts as normal."""
    events = []
    for line in text.split('\n'):
        m = LAST.match(line)
        if not m:
            continue
        kind, mon, day, year, h, mi = m.groups()
        try:
            t = datetime.datetime.strptime('%s %s %s %s %s' % (mon, day, year, h, mi), '%b %d %Y %H %M')
        except ValueError:
            continue
        events.append((kind, t))
    state = 2
    for i, (kind, when) in enumerate(events):
        if kind == 'boot time':
            if i + 1 < len(events):
                state = 0 if events[i + 1][0] == 'shutdown time' else 1
            if state == 1 and plug is not None:
                on = plug()
                # `last` shows minutes only, so allow a minute before and four after
                if on is not None and -60 <= (when - on).total_seconds() <= 240:
                    state = 0
            break
    week = sum(1 for k, t in events if k == 'boot time' and (now - t).total_seconds() < 7 * 86400)
    return state, week


def backup_info(now):
    """(days since the last System backup, words). 9999 = never, -1 = cannot tell."""
    try:
        made = os.path.getmtime(BACKUP)
    except FileNotFoundError:
        if os.path.isdir(os.path.dirname(BACKUP)):
            return 9999, 'Never'
        return -1, 'Unknown'
    except OSError:
        return -1, 'Unknown'
    when = datetime.datetime.fromtimestamp(made)
    words = '%s %d %d %d:%02d %s' % (when.strftime('%b'), when.day, when.year,
                                     when.hour % 12 or 12, when.minute, 'AM' if when.hour < 12 else 'PM')
    return int(max(0, now - made) // 86400), words


def problems(p, vals, down, up_hours, extra=()):
    """The words for everything that is wrong right now."""
    skip = {x.strip().lower() for x in str((p or {}).get('ignore_checks') or '').split(',') if x.strip()}
    out = []

    def add(check, bad, word):
        if bad and check not in skip:
            out.append(word)

    for name in down:
        add('services', True, name + ' stopped')

    def over(key, setting, default):
        limit = _int(p, setting, default)
        return limit > 0 and vals.get(key, -1) >= limit

    add('storage', vals.get('GV9') == 1, 'Storage error')
    add('disk', over('GV3', 'disk_alert_percent', 90), 'Disk almost full')
    add('memory', over('GV16', 'memory_alert_percent', 95), 'Memory high')
    add('swap', over('GV4', 'swap_alert_percent', 80), 'Swap high')
    add('temperature', over('GV5', 'cpu_alert_temp_f', 185), 'CPU hot')
    limit = _int(p, 'backup_alert_days', 7)
    days = vals.get('GV12', -1)
    if limit > 0:
        add('backup', days == 9999, 'No backup yet')
        add('backup', limit < days < 9999, 'Backup overdue')
    add('restart', vals.get('GV14') == 1 and up_hours is not None and up_hours < 24, 'Unexpected restart')
    for check, word in extra:
        add(check, True, word)
    return out


def _rest(ctrl, path):
    """One read through the plugin's API access. None if not allowed or not answered."""
    isy = getattr(ctrl, '_eh_isy', None)
    if isy is None:
        return None
    for _ in range(10):
        if isy.valid or isy.unauthorized:
            break
        time.sleep(1)
    if isy.unauthorized:
        ctrl.poly.Notices['eh_access'] = ('ACTION NEEDED: tick Allow API Access on this plugin page, press Save, then restart the plugin. '
                                          'Until then the EISY Inventory node will not appear, and program errors, loops and '
                                          'Insteon devices are not checked.')
        return None
    try:
        out = isy.cmd(path)
    except Exception as ex:
        LOGGER.warning('EISY Health: %s not read: %s', path, ex)
        return None
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def _error_log(ctrl):
    out = _rest(ctrl, '/rest/log/error')
    if out is not None:
        ctrl._eh_loglines = sum(1 for x in out.split('\n') if x.strip())
    return None if out is None else out[-4000000:]


def _errors(ctrl, force, up_hours):
    now = time.time()
    last = getattr(ctrl, '_eh_err', None)
    # leave the engine alone while it is still starting
    if not force and up_hours is not None and up_hours * 60 < 10:
        return last[1] if last else (-1, -1)
    if last and not force and now - last[0] < ERROR_EVERY:
        return last[1]
    text = _error_log(ctrl)
    found = None if text is None else count_errors(text, datetime.datetime.now())
    if found is not None:
        ctrl.poly.Notices.delete('eh_access')
    elif text is not None and not getattr(ctrl, '_eh_warned', False):
        LOGGER.warning('EISY Health: the error log answer was not understood; error counts show -1')
        ctrl._eh_warned = True
    result = found or (-1, -1)
    ctrl._eh_err = (now, result)
    return result


def general(ctrl):
    """The values on the main node."""
    p = getattr(ctrl, '_params', {}) or {}
    now = time.time()
    vals, words = {}, {}
    up = None
    m = re.search(r'sec = (\d+)', _run(['sysctl', '-n', 'kern.boottime']))
    if m:
        up = (now - int(m.group(1))) / 3600.0
        vals['GV0'] = round(up, 1)
        vals['GV1'] = 1 if up * 60 < max(1, _int(p, 'reboot_minutes', 60)) else 0
    ps_out = _run(['ps', '-axww', '-o', 'comm,args'])
    down = []
    if ps_out:
        down = [name for name, needle in SERVICES if needle not in ps_out]
        vals['GV2'] = len(down)
    pools = [int(x) for x in re.findall(r'(\d+)%', _run(['zpool', 'list', '-H', '-o', 'capacity']))]
    if not pools:
        pools = [int(x) for x in re.findall(r'(\d+)%', _run(['df', '-k', '/']))]
    if pools:
        vals['GV3'] = max(pools)
    sw = _run(['swapinfo', '-k']).strip().splitlines()
    if sw:
        mm = re.search(r'(\d+)%', sw[-1])
        if mm:
            vals['GV4'] = int(mm.group(1))
    mm = re.search(r'([\d.]+)C', _run(['sysctl', '-n', 'dev.cpu.0.temperature']))
    if mm:
        vals['GV5'] = round(float(mm.group(1)) * 9 / 5 + 32, 1)
    total = _sysctl('vm.stats.vm.v_page_count')
    free = _sysctl('vm.stats.vm.v_free_count')
    idle = _sysctl('vm.stats.vm.v_inactive_count')
    if total and free is not None and idle is not None:
        # the file cache is given back when programs need it, so it is not counted
        cache = (_sysctl('kstat.zfs.misc.arcstats.size') or 0) // (_sysctl('vm.stats.vm.v_page_size') or 4096)
        vals['GV16'] = max(0, min(100, round(100.0 * (total - free - idle - cache) / total)))
    try:
        vals['GV8'] = round(os.getloadavg()[0], 2)
    except Exception:
        pass
    z = _run(['zpool', 'status', '-x'])
    if z:
        vals['GV9'] = 0 if 'all pools are healthy' in z else 1
    vals['GV12'], words['GV13'] = backup_info(now)
    out = _run(['last', '-y'])
    if out:
        host = str((p or {}).get('power_plug_ip') or '').strip()
        vals['GV14'], vals['GV15'] = restarts(out, datetime.datetime.now(),
                                              (lambda: plug_on_since(host)) if host else None)
    return p, vals, words, down, up


def _slow(ctrl, force, early):
    """Updates, internet and Insteon: every 15 minutes, or when asked."""
    now = time.time()
    last = getattr(ctrl, '_eh_slow', None)
    if last and not force and now - last[0] < ERROR_EVERY:
        return last[1]
    rows = checks.plugin_rows()
    found = {'updates': checks.updates(rows), 'net': checks.internet(), 'clock': checks.clock_status(),
             'insteon': None, 'inventory': None, 'iox_zone': ''}
    if not early or force:
        out = _rest(ctrl, '/rest/time')
        m = re.search(r'<TzId>(.*?)</TzId>', out or '')
        found['iox_zone'] = m.group(1) if m else ''
        nodes, status = _rest(ctrl, '/rest/nodes'), _rest(ctrl, '/rest/status')
        if nodes and status:
            try:
                found['insteon'] = checks.insteon(nodes, status)
            except Exception as ex:
                LOGGER.warning('EISY Health: Insteon check failed: %s', ex)
        if nodes:
            try:
                time.sleep(1)
                progs = _rest(ctrl, '/rest/programs?subfolders=true')
                time.sleep(1)
                ivars = _rest(ctrl, '/rest/vars/get/1')
                time.sleep(1)
                svars = _rest(ctrl, '/rest/vars/get/2')
                time.sleep(1)
                net = _rest(ctrl, '/rest/networking/resources')
                found['inventory'] = checks.inventory(nodes, progs, ivars, svars, net, rows)
            except Exception as ex:
                LOGGER.warning('EISY Health: inventory counts failed: %s', ex)
    # right after a restart nothing from the engine is read, so look again soon
    ctrl._eh_slow = (0 if early else now, found)
    return found


def _loops(ctrl, p, early):
    if early:
        return None
    out = _rest(ctrl, '/rest/programs?subfolders=true')
    if not out:
        return None
    state = getattr(ctrl, '_eh_loop', None)
    if state is None:
        state = ctrl._eh_loop = {}
    try:
        recent = checks.recent_programs(out, datetime.datetime.now())
    except Exception as ex:
        LOGGER.warning('EISY Health: program list not understood: %s', ex)
        return None
    names = checks.loops(state, recent, (p or {}).get('ignore_programs'), time.time())
    if not names:
        return names
    # watch the suspects for a minute: only a program that keeps re-running is a loop
    samples = [checks.run_times(out)]
    for _ in range(checks.CONFIRM_READS):
        time.sleep(checks.CONFIRM_GAP)
        again = _rest(ctrl, '/rest/programs?subfolders=true')
        if not again:
            return None
        try:
            samples.append(checks.run_times(again))
        except Exception as ex:
            LOGGER.warning('EISY Health: program list not understood on the second read: %s', ex)
            return None
    return checks.still_running(names, samples)


def collect(ctrl, force):
    """{node address: (values, words)} for every node."""
    p, vals, words, down, up = general(ctrl)
    early = up is not None and up * 60 < 10
    slow = _slow(ctrl, force, early)
    extra, nodes = [], {}

    # system
    sv, sw = {}, {}
    waiting = slow['updates']
    sv['GV0'] = -1 if waiting is None else len(waiting)
    sw['GV1'] = 'Unknown' if waiting is None else (', '.join(waiting) or 'None')
    sw['GV2'], sv['GV3'] = checks.zone_status((p or {}).get('expected_time_zone'), slow['iox_zone'])
    sv['GV4'] = slow['clock']
    sv['GV5'], sv['GV6'] = slow['net']
    if sv['GV3'] in (1, 2, 3):
        extra.append(('time zone', {1: 'Time zone mismatch', 2: 'Time zone changed', 3: 'Wrong time zone'}[sv['GV3']]))
    if sv['GV4'] == 1:
        extra.append(('clock', 'Clock not in sync'))
    if sv['GV5'] == 0:
        extra.append(('internet', 'Internet down'))
    sv['ST'] = 2 if any(c in ('time zone', 'clock', 'internet') for c, _ in extra) else (1 if waiting else 0)
    for driver, package in (('GV7', 'isy'), ('GV8', 'pg3x'), ('GV9', 'eisyui'), ('GV10', 'udx')):
        sw[driver] = _run(['pkg', 'query', '%v', package]).strip() or 'Unknown'
    sw['GV11'] = os.uname().release.split('-')[0]
    nodes['system'] = (sv, sw)

    # errors
    ev, ew = {}, {}
    ev['GV0'], ev['GV1'] = _errors(ctrl, force, up)
    looping = _loops(ctrl, p, early)
    ev['GV2'] = 2 if looping is None else (1 if looping else 0)
    ew['GV3'] = 'Unknown' if looping is None else (looping[0] if looping else 'None')
    ew['GV4'] = 'Program Watch coming soon'
    rows = checks.plugin_rows()
    if rows is None or early:
        ev['GV5'], ev['GV6'] = 2, -1
    else:
        stopped = checks.not_connected(rows)
        ev['GV5'], ev['GV6'] = (1 if stopped else 0), len(stopped)
    ew['GV7'] = 'Plugin Watch coming soon'
    restarted, age, cpu = checks.engine(None if up is None else up * 3600)
    ev['GV8'] = 2 if restarted is None else restarted
    ev['GV9'] = -1 if cpu is None else cpu
    if ev['GV0'] > 0:
        extra.append(('program errors', 'Program errors'))
    if ev['GV1'] > 0:
        extra.append(('queue', 'Queue full'))
    if looping:
        extra.append(('loop', 'Possible program loop'))
    if ev['GV5'] == 1:
        extra.append(('plugins', 'Plugin not connected'))
    if restarted and age < 86400:
        extra.append(('iox', 'IoX restarted by itself'))
    limit = _int(p, 'iox_cpu_alert_percent', 80)
    busy = limit > 0 and cpu is not None and cpu >= limit and not early
    if busy and getattr(ctrl, '_eh_busy', False):
        extra.append(('iox', 'IoX very busy'))
    ctrl._eh_busy = busy
    ev['ST'] = 1 if (ev['GV0'] > 0 or ev['GV1'] > 0 or looping or ev['GV5'] == 1 or restarted) else 0
    nodes['errors'] = (ev, ew)

    # Inventory: plain counts, only when the eisy answered
    inv = slow.get('inventory')
    if inv:
        inv = dict(inv)
        lines = getattr(ctrl, '_eh_loglines', None)
        if lines is not None:
            inv['GV10'] = lines
        inv['ST'] = 0 if min(inv.values()) >= 0 else 1
        nodes['inventory'] = (inv, {})

    # Insteon, only where there are Insteon devices
    found = slow['insteon']
    if found:
        silent = found['silent']
        nodes['insteon'] = ({'ST': 1 if silent else 0, 'GV0': found['devices'], 'GV1': len(silent),
                             'GV3': found['blank'], 'GV4': found['disabled']},
                            {'GV2': silent[0] if silent else 'None', 'GV5': 'Insteon Watch coming soon'})
        if silent:
            extra.append(('insteon', 'Insteon device not responding'))

    wrong = problems(p, vals, down, up, extra)
    vals['GV10'] = 1 if wrong else 0
    words['GV11'] = ', '.join(wrong) or 'None'
    nodes['ctl'] = (vals, words)
    return nodes


def publish(ctrl, nodes):
    shown = getattr(ctrl, '_eh_shown', None)
    if shown is None:
        shown = ctrl._eh_shown = {}
    new = [(a, d, w) for a, (_, words) in nodes.items() for d, w in words.items() if shown.get((a, d)) != w]
    targets = {a: (ctrl if a == 'ctl' else health_nodes.get(ctrl, a)) for a in nodes}
    if new:
        try:
            wordbook.prime(ctrl.poly, 'eh_words', [w for _, _, w in new if w != 'None'])
        except Exception as ex:
            LOGGER.error('EISY Health: word list failed: %s', ex)
        for address, driver, word in new:
            try:
                wordbook.show(targets[address], driver, 'eh_words', word)
                shown[(address, driver)] = word
            except Exception as ex:
                LOGGER.error('EISY Health: word %s failed: %s', driver, ex)
    # say so on the screen, instead of leaving a 0, for anything this EISY cannot report
    units = {d['driver']: d['uom'] for d in health_nodes.drivers_for('controller')}
    for k in HARDWARE:
        if k in nodes['ctl'][0]:
            continue
        number, word = {'GV1': (2, 'Not Supported'), 'GV9': (2, 'Not Supported'),
                        'GV14': (2, 'Unknown')}.get(k, (0, 'Not Supported'))
        try:
            ctrl.setDriver(k, number, uom=25, text=word, force=True)
        except Exception as ex:
            LOGGER.error('EISY Health: setDriver %s failed: %s', k, ex)
    # the main node last, so a program on Health Problem finds the details already there
    for address in sorted(nodes, key=lambda a: a == 'ctl'):
        for k, v in nodes[address][0].items():
            try:
                if address == 'ctl':
                    # give the unit each time: it changes while a value shows Not Supported
                    targets[address].setDriver(k, v, uom=units[k])
                else:
                    targets[address].setDriver(k, v)
            except Exception as ex:
                LOGGER.error('EISY Health: setDriver %s failed: %s', k, ex)
    ctrl.setDriver('ST', 1)


def poll(ctrl, force=False):
    p = getattr(ctrl, '_params', {}) or {}
    every = max(1, _int(p, 'check_minutes', 5)) * 60
    with LOCK:
        now = time.time()
        if not force and now - getattr(ctrl, '_eh_last', 0.0) < every - 5:
            return
        ctrl._eh_last = now
        publish(ctrl, collect(ctrl, force))
        try:
            with open(os.path.join(HERE, 'persist', 'last_poll_ok'), 'w') as f:
                f.write('%d\n' % time.time())
        except OSError as ex:
            LOGGER.warning('EISY Health: could not note the check: %s', ex)
