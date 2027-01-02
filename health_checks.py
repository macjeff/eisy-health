"""The checks behind the System, Errors and Insteon nodes. Everything here only reads."""
import datetime
import json
import os
import re
import sqlite3
import subprocess
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_DB = '/var/eisyui/db/eisy.db'
ZONE_FILE = '/var/db/zoneinfo'
ZONE_MEMORY = os.path.join(HERE, 'persist', 'zone.json')
PACKAGES = (('isy', 'IoX'), ('pg3x', 'PG3x'), ('eisyui', 'eisy-ui'), ('udx', 'UDX'),
            ('FreeBSD-kernel-eisy', 'eisy system'))
LOOP_CHECKS = 4
LOOP_BURST = 12  # this many programs running at once is a burst (a restart, a scene), not a loop
LOOP_GAP = 240
RECENT = 90
CONFIRM_READS = 3
CONFIRM_GAP = 20


def run(args, t=10):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=t).stdout
    except Exception:
        return ''


def plugin_rows():
    """(name, version, latestVersion, isLocal, enabled, connected) or None. No other columns are read."""
    try:
        db = sqlite3.connect('file:%s?mode=ro' % PLUGIN_DB, uri=True, timeout=5)
        try:
            return list(db.execute('select name, version, latestVersion, isLocal, enabled, connected from Plugin'))
        finally:
            db.close()
    except sqlite3.Error:
        return None


def newer(have, latest):
    return bool(have and latest and have != latest
                and run(['pkg', 'version', '-t', have, latest]).strip() == '<')


def updates(rows):
    """Names of everything with a newer version waiting. None if nothing could be read."""
    found, read = [], False
    for package, label in PACKAGES:
        have = run(['pkg', 'query', '%v', package]).strip()
        latest = run(['pkg', 'rquery', '-r', 'udi', '%v', package]).strip()
        if have and latest:
            read = True
            if newer(have, latest):
                found.append(label)
    for name, have, latest, local, _, _ in rows or []:
        read = True
        if not local and name not in found and newer(have, latest):
            found.append(name)
    return found if read else None


def not_connected(rows):
    """Plugins that are switched on but not connected."""
    return [r[0] for r in rows if r[4] and not r[5]]


def zone_status(expected, iox_zone, now=None):
    """(words for the zone, 0 OK / 1 mismatch / 2 changed / 3 not the expected one / 4 unknown)."""
    now = now or time.time()
    try:
        with open(ZONE_FILE) as f:
            zone = f.read().strip()
    except OSError:
        zone = ''
    if not zone:
        return 'Unknown', 4
    time.tzset()
    offset = time.localtime(now).tm_gmtoff / 3600.0
    words = '%s (UTC%+g)' % (zone, offset)
    if iox_zone and iox_zone != zone:
        return words, 1
    if expected:
        return words, 0 if expected.strip().lower() == zone.lower() else 3
    try:
        with open(ZONE_MEMORY) as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    if saved.get('zone') != zone:
        # a different zone is reported for two days, then taken as intended
        saved = {'zone': zone, 'changed': now if saved.get('zone') else 0}
        try:
            with open(ZONE_MEMORY, 'w') as f:
                json.dump(saved, f)
        except OSError:
            pass
    return words, 2 if now - saved.get('changed', 0) < 2 * 86400 else 0


def clock_status():
    """0 in sync, 1 not in sync, 2 unknown."""
    out = run(['ntpq', '-pn'])
    if not out.strip():
        return 2
    return 0 if any(line.startswith('*') for line in out.splitlines()) else 1


def internet():
    """(1 connected / 0 down, round trip in ms or -1)."""
    for host in ('1.1.1.1', '8.8.8.8'):
        out = run(['ping', '-c', '2', '-t', '4', host])
        m = re.search(r'= [\d.]+/([\d.]+)/', out)
        if m:
            return 1, round(float(m.group(1)))
    return 0, -1


def engine(up_seconds):
    """(IoX restarted on its own, seconds since it started, IoX CPU percent) or Nones."""
    for line in run(['ps', '-axo', 'etimes,pcpu,comm']).splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3 and parts[2].startswith('isy-freebsd'):
            age, cpu = int(parts[0]), float(parts[1])
            restarted = up_seconds is not None and age < up_seconds - 900
            return (1 if restarted else 0), age, round(cpu)
    return None, None, None


def recent_programs(xml, now):
    """{id: name} of programs that ran within the last RECENT seconds."""
    found = {}
    for prog in ET.fromstring(xml).iter('program'):
        last = prog.findtext('lastRunTime')
        if not last or prog.get('folder') == 'true':
            continue
        try:
            when = datetime.datetime.strptime(last.strip(), '%Y/%m/%d %I:%M:%S %p')
        except ValueError:
            continue
        if 0 <= (now - when).total_seconds() < RECENT:
            found[prog.get('id')] = prog.findtext('name') or prog.get('id')
    return found


def run_times(xml):
    """{name: when it last ran} for every program, as the engine writes it."""
    found = {}
    for prog in ET.fromstring(xml).iter('program'):
        last = prog.findtext('lastRunTime')
        if last and prog.get('folder') != 'true':
            found.setdefault(prog.findtext('name') or prog.get('id'), []).append(last.strip())
    return {name: sorted(times) for name, times in found.items()}


def still_running(names, samples):
    """Only the programs that ran again between every pair of reads."""
    return [n for n in names
            if all(n in b and a.get(n) != b[n] for a, b in zip(samples, samples[1:]))]


def loops(state, recent, ignore, when):
    """Programs found just run on several checks in a row. state is kept between checks."""
    if when - state.get('at', 0) >= LOOP_GAP:
        old = state.get('streak', {})
        if len(recent) > LOOP_BURST:
            recent = {}  # a burst of programs: start counting again afterwards
        state['streak'] = {i: old.get(i, 0) + 1 for i in recent}
        state['names'] = recent
        state['at'] = when
    skip = {x.strip().lower() for x in str(ignore or '').split(',') if x.strip()}
    return sorted(state['names'][i] for i, n in state.get('streak', {}).items()
                  if n >= LOOP_CHECKS and state['names'][i].lower() not in skip)


def insteon(nodes_xml, status_xml):
    """Counts for the Insteon node, or None when there are no Insteon devices."""
    status = {}
    for node in ET.fromstring(status_xml).iter('node'):
        status[node.get('id')] = {p.get('id'): p.get('value') for p in node.findall('property')}
    devices, silent, blank, disabled = 0, [], 0, 0
    for node in ET.fromstring(nodes_xml).iter('node'):
        family = node.findtext('family')
        address = node.findtext('address') or ''
        if family not in (None, '1') or not re.match(r'^[0-9A-F]{1,2}( [0-9A-F]{1,2}){3}$', address, re.I):
            continue
        name = node.findtext('name') or address
        props = status.get(address, {})
        primary = address.endswith(' 1')
        off = node.findtext('enabled') == 'false'
        if primary:
            devices += 1
            disabled += 1 if off else 0
            if not off and props.get('ST') == '':
                blank += 1
        if not off and props.get('ERR') not in (None, '', '0'):
            silent.append(name)
    if not devices:
        return None
    return {'devices': devices, 'silent': silent, 'blank': blank, 'disabled': disabled}


def _root(xml):
    try:
        return ET.fromstring(xml)
    except (ET.ParseError, TypeError, ValueError):
        return None


def inventory(nodes_xml, progs_xml, ivars_xml, svars_xml, net_xml, rows):
    """Plain counts for the Inventory node. -1 means that count could not be read."""
    v = {'GV%d' % i: -1 for i in range(14)}
    root = _root(nodes_xml)
    if root is not None:
        nodes, groups, folders = root.findall('node'), root.findall('group'), root.findall('folder')
        zwave = plugin = insteon = zigbee = matter = 0
        for node in nodes:
            address = node.findtext('address') or ''
            family = (node.findtext('family') or '').strip()
            if family == '14':
                zigbee += 1
            elif family == '15':
                matter += 1
            elif re.match(r'^Z[WY]\d+', address) or family in ('12', '4'):
                zwave += 1
            elif re.match(r'^n\d+', address):
                plugin += 1
            else:
                insteon += 1
        v.update(GV0=len(nodes) + len(groups) + len(folders), GV1=len(groups), GV2=insteon,
                 GV3=zwave, GV4=plugin, GV5=len(folders), GV12=zigbee, GV13=matter)
    root = _root(progs_xml)
    if root is not None:
        v['GV6'] = sum(1 for p in root.iter('program') if p.get('folder') != 'true')
    for key, xml in (('GV7', ivars_xml), ('GV8', svars_xml)):
        root = _root(xml)
        if root is not None:
            v[key] = len(list(root.iter('var')))
    root = _root(net_xml)
    if root is not None:
        v['GV9'] = len(list(root.iter('NetRule')))
    elif net_xml and 'RES.CFG' in net_xml:
        v['GV9'] = 0
    if rows is not None:
        v['GV11'] = len(rows)
    return v
