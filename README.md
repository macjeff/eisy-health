# EISY Health

EISY Health tells you when your eisy itself has a problem, and says what it is in plain words. It also shows your last System backup, updates that are waiting, and whether the last restart was normal or a power loss or crash. One Health Problem value covers stopped core services, storage errors, an almost full disk, high memory or swap, a hot CPU, a missing or old backup, unexpected restarts, a wrong or changed time zone, a clock out of sync, internet loss, program errors, a full queue, a possible looping program, a plugin that is not connected and Insteon devices that are not responding, so one program can watch everything. Four nodes keep it readable: EISY Health for health and backups; EISY System for updates, time zone, clock, internet and versions; EISY Errors for program errors, loops, plugin errors and how busy IoX is; and EISY Insteon for device counts, devices not responding and blank status. It only reads and never changes anything or sends a command to a device. To set up, tick Allow API Access on the plugin page, press Save and restart the plugin, then make one program that notifies you when Health Problem is True. No other settings are needed. Coming soon, also free: Plugin Watch, Program Watch and Insteon Watch. Free. FULLY COMPATIBLE WITH NEW EISY PLUGINS.

**Support:** this plugin is read only and only reads data from your eisy. Universal Devices does not support it. If you have a problem, please post in the EISY Health forum and we will do our best to fix it. For EISY only, not Polisy. Not every EISY model will support all features.

![EISY Health on the eisy](eisy_health_nodes.png)

## Instructions

It watches the eisy itself and only reads. It never changes anything and never sends a command to a device.

### Set up

1. **Turn on API access.** Tick **Allow API Access** on this page, press **Save**, then restart the plugin. It is used to read the error log, the program list, the time zone and Insteon status.
2. **Wait about 15 minutes.** Some checks are not made in the first 10 minutes after a restart. **Refresh Now** on the EISY Health Controller node checks at once. If a node is missing in the Admin Console, close it and open it again.
3. **Make one alert program.** **If** EISY Health Controller *Health Problem* is True, **Then** send a notification. Add the *Problem* value to the message so it says what is wrong.
4. **Make a System backup** if you never have (System page, Backup). Until then EISY Health reports *No backup yet*. If you do not want to be reminded, set backup_alert_days to 0.

### The nodes

**EISY Health Controller** - Health Problem and Problem, last System backup, last restart (Normal or Unexpected, meaning power loss or crash), restarts in 7 days, uptime, core services, disk, memory, swap, CPU temperature, load and storage.

**EISY System** - updates waiting and their names (install them from the System page or the Plugins dashboard), time zone, clock, internet connection and response time, and the installed versions. Time Zone Check shows Mismatch when IoX and the eisy disagree, and Changed for two days after the zone changes.

**EISY Errors** - program errors and queue full messages in the last hour, a possible program loop with the program's name, plugins that are switched on but not connected, whether IoX restarted by itself, and how busy IoX is. A loop is *possible* when a program had just run on three checks in a row and then ran again at least every 20 seconds while it was watched for one more minute; put programs that are meant to run all the time in ignore_programs.

**EISY Insteon** (only when you have Insteon devices) - how many there are, how many are not responding and the first one's name, blank status and disabled devices. Some battery devices show a blank status normally.

### Settings (all optional)

| Setting | Default | What it does |
|---|---|---|
| check_minutes | 5 | How often the values refresh |
| reboot_minutes | 60 | How long Just Rebooted stays True after a restart |
| disk_alert_percent | 90 | Disk Used at or above this is a problem |
| memory_alert_percent | 95 | Memory Used at or above this is a problem |
| swap_alert_percent | 80 | Swap Used at or above this is a problem |
| cpu_alert_temp_f | 185 | CPU Temperature (F) at or above this is a problem |
| iox_cpu_alert_percent | 80 | IoX CPU at or above this on two checks in a row is a problem |
| backup_alert_days | 7 | A last backup older than this is a problem |
| expected_time_zone | (empty) | For example America/New_York. Any other zone is a problem |
| ignore_programs | (empty) | Program names that are never reported as a loop, separated by commas |
| ignore_checks | (empty) | Checks that should never count as a problem, separated by commas: services, storage, disk, memory, swap, temperature, backup, restart, program errors, queue, loop, plugins, iox, time zone, clock, internet, insteon |

Put 0 in a limit to turn that check off. -1 or Unknown means a value could not be read.

### Coming soon, also free

- **Plugin Watch** - which plugin stopped, and help getting it going again
- **Program Watch** - programs that stop loading after a restart
- **Insteon Watch** - deeper care for Insteon devices

## 1.0.1 - December 25, 2026

- Values your EISY does not report now show Not Supported instead of 0.
- Added a support note.

## 1.0.2 - December 25, 2026

- Program loop is reported only if the program keeps running while it is watched for one minute, so busy programs are no longer flagged.

