# EISY Health

NEW in 2.0: EISY Inventory, a new node with plain counts of what is on your eisy (devices, scenes, Insteon, Z-Wave, Zigbee, Matter, programs, variables and more). It does everything ST Inventory does, plus Zigbee and Matter counts.

Also supports UD Mobile and Alexa direct alerts (requires the [Alexa Devices plugin](https://github.com/macjeff/alexa-devices-eisy)).

EISY Health tells you when your eisy itself has a problem, and says what it is in plain words. It shows your last System backup, updates that are waiting, whether the last restart was normal or a power loss, a wrong time zone, a possible program loop, plugin errors and Insteon devices that are not responding. One Health Problem value covers them all, so one program can watch everything. Read only. Tick Allow API Access for the program and Insteon checks.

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

**EISY Inventory** - plain counts of what is on your eisy: devices (devices, scenes and folders together), scenes, Insteon, Z-Wave, Zigbee, Matter and plugin nodes, device folders, programs, integer and state variables, network resources, lines in the error log and plugins installed. Counted every 15 minutes; needs Allow API Access. It does everything ST Inventory does, plus Zigbee and Matter counts.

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
| power_plug_ip | (empty) | Address of the Kasa smart plug the eisy is plugged into (local network, no sign-in needed). A restart a moment after that plug was switched on counts as a planned power cycle, not an Unexpected restart. |

Put 0 in a limit to turn that check off. -1 or Unknown means a value could not be read.

### Coming soon, also free

- **Plugin Watch** - which plugin stopped, and help getting it going again
- **Program Watch** - programs that stop loading after a restart
- **Insteon Watch** - deeper care for Insteon devices

## Support

This plugin is read only and only reads data from your eisy. Universal Devices does not support it. If you have a problem, please post in the EISY Health forum and we will do our best to fix it. For EISY only, not Polisy. Not every EISY model will support all features. A value your EISY does not report shows Not Supported.

## 1.0.1

- Values your EISY does not report now show Not Supported instead of 0.

## 1.0.2 - December 25, 2026

- Program loop is reported only if the program keeps running while it is watched for one minute, so busy programs are no longer flagged.

## 2.0.0 - December 29, 2026

- New EISY Inventory node: plain counts of devices (devices, scenes and folders together), scenes, Insteon, Z-Wave, Zigbee, Matter and plugin nodes, device folders, programs, integer and state variables, network resources, lines in the error log and plugins installed. Counted every 15 minutes. Needs Allow API Access.
- It does everything ST Inventory does, plus Zigbee and Matter counts.
- Nothing else changed. Your existing programs and settings keep working.

## 2.0.1 - December 29, 2026
- If Allow API Access is not ticked, the message on the plugin page now says so plainly, including that the EISY Inventory node will not appear until it is.

## 2.1.0 - December 30, 2026

- The Echo for Alexa alerts can be chosen by its name (for example Kitchen) or its number. The Alexa instructions are rewritten step by step. Names need Alexa Devices 2.2 or newer.
- New optional setting power_plug_ip: the address of a Kasa smart plug the eisy is plugged into. A restart a moment after that plug was switched on counts as a planned power cycle, not an Unexpected restart. Leave it empty to turn this off.
- A program list that cannot be read on the second check no longer stops the program loop check.

## 2.1.1 - January 1, 2027

- Looser program-loop alert: a program must now run 4 checks in a row (was 3) before it is reported as a possible loop, and a burst of more than 12 programs running at once (for example after a restart) no longer counts as a loop.

## Phone alerts (UD Mobile)

Supports direct UD Mobile alerts, with no program to write: a health problem (with what it is), the eisy having just rebooted, and updates waiting. Off until you turn them on.

1. On your phone, install the UD Mobile app, sign in to this eisy and allow notifications.
2. In this plugin's Configuration, add a custom parameter named `phone_alerts` with the value `yes`, and Save.
3. Optional: to alert one UD Mobile group only, add `alert_group` with the group's name exactly as UD Mobile shows it.
4. Optional: add `alert_skip` with the alerts you do not want, separated by commas: problem, reboot, updates.
5. Reload the eisy page, open the EISY Health Controller node and press **Send Test Alert**.

## Alexa alerts

Supports Alexa alerts (requires the Alexa Devices plugin): your Echo or speaker group says the same alerts. Off until you turn them on.

1. Install **Alexa Devices**, version 2.2 or newer, from the eisy plugin store, and sign it in to Amazon. Page: https://github.com/macjeff/alexa-devices-eisy Forum: https://forum.universal-devices.com/topic/47873-alexa-devices-21-speaks-for-other-plugins/
2. In this plugin's Configuration, add `alexa_alerts` with the value `yes`, and Save.
3. Choose the Echo or speaker group: which Echo or speaker group speaks. Leave it empty and every Echo speaks. To use one, type its **name** (for example `Kitchen`) or its **number** (for example `5`). Capitals, spaces and apostrophes do not matter: `Jeffs office` finds Jeff's office. Names need Alexa Devices 2.2 or newer. See "Pick which Echo speaks" below for how to find the name and the number.
4. Optional: `alexa_message` for your own wording, with {what} where the alert goes. Start it with `[announce]` for a chime.
5. Press **Send Test Alert**. The Echo says it within a few seconds.

### Pick which Echo speaks

By default every Echo speaks. To use just one:

1. In eisy-ui, open the **Alexa Devices** plugin and click its **Announcements** node.
2. Press **Set Target**. The list shows every Echo and speaker group with its number, like **Kitchen (5)** or **Jeffs office (11)**. Do not choose one; just read it and close the list.
3. Open this plugin's **Configuration** page, add the setting **alexa_device**, and type the name (`Kitchen`) or the number (`5`). Press **Save**.
4. Press **Send Test Alert** on this plugin's controller node and listen. The Echo you picked should speak.

Good to know:
- A name or a number both work. Names are easier to read; numbers are shorter.
- If two Echos have similar names, type the whole name. A name that fits two Echos is refused, and the log says so.
- If the name matches no Echo, nothing is spoken and the log says "no Echo called ...". Check the spelling against the Set Target list.
- Speaker groups work too, so one group can reach many Echos.
- If you ever delete and reinstall Alexa Devices, names keep working, but numbers might change. Check the Set Target list again.
- To pick the Echo for one message only, start `alexa_message` with `[device Kitchen]` or `[device 5]`. Start it with `[announce]` for the announcement chime. You can use both: `[device Kitchen] [announce] Heads up. {what}`.

`alert_skip` applies to both. Alerts are checked once a minute, starting a few minutes after the plugin starts. They are extra notice only.

## Plugin notices

The messages this plugin shows on its own page about a problem (a failed sign-in, a lost connection and the like) can also alert you. Each is a separate setting, off until you add it: add a custom parameter named `Alert on plugin problem to UD Mobile` with the value `yes`, and/or one named `Alert on plugin problem to Alexa` with the value `yes`, then Save. Optional: `notice_group` sends the UD Mobile ones to another group than `alert_group`. Each problem is sent once, when it first appears. Alexa speaks on the Echo or speaker group set in `alexa_device` (empty is every Echo) and needs the Alexa Devices plugin.
