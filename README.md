# Access Watch

A tray shield for Linux that shows whether someone may have remote access to your computer. It checks every 5 seconds and sends a desktop alert when it finds something new.

| Shield | Meaning |
|---|---|
| Green | Nothing found |
| Amber | Worth a look, or something couldn't be checked |
| Red | Someone may have access |

Access Watch only reports. It doesn't block or disconnect anything.

## What it checks

| Check | Shield |
|---|---|
| TCP ports that can be reached from the network | Amber |
| Incoming connections to those ports | Red |
| Remote logins, such as SSH | Red |
| Remote-access tools, such as AnyDesk, TeamViewer, RustDesk, VNC, ngrok or Tailscale | Red |
| Claude Code sessions using Remote Control | Red |
| Claude desktop app sharing folders, or handling a remote request in the last 5 minutes | Red |
| Claude Code or the desktop app can't be checked properly | Amber |

The menu also shows whether the `ufw` firewall is on and who is signed in. These don't change the shield.

## Requirements

Written for and used on Ubuntu 26.04 with GNOME. Other systemd-based desktops may work if they support StatusNotifierItem tray icons; Ubuntu's AppIndicators extension provides this.

```bash
sudo apt install python3-gi gir1.2-dbusmenu-glib-0.4 gir1.2-gdkpixbuf-2.0 librsvg2-common libnotify-bin iproute2
```

## Install

```bash
git clone https://github.com/visionEye0/access-watch.git
cd access-watch
sudo install -o root -g root -m 755 access-watch /usr/local/bin/access-watch
sudo install -o root -g root -m 644 access-watch.service /etc/systemd/user/access-watch.service
sudo systemctl --global enable access-watch.service
systemctl --user daemon-reload
systemctl --user start access-watch.service
```

This starts it at login for every account on the computer. To update, pull the changes, repeat the first `install` command, then run `systemctl --user restart access-watch.service` in each signed-in account.

To check that it works, choose **Run live test** in the tray menu. It opens a port for 12 seconds, and the shield should turn amber.

## Settings

- **Ignore a port:** add its number, one per line, to `~/.config/access-watch/allow`.
- **Claude desktop app linked but idle:** the app keeps a connection open for remote requests while it runs. This leaves the shield green by default. Set `DESKTOP_IDLE = 1` in `access-watch` to make it amber.
- **Alert log:** `~/.local/state/access-watch.log`

## Limits

- Claude checks rely on undocumented files and logs, so an update could break them. Access Watch alerts you when it sees a new Claude version: connect Remote Control once and check that the shield turns red.
- Each account's shield reads only that account's Claude sessions and desktop app.
- It finds remote-access tools by process name, so a renamed or unknown tool can be missed.
- It covers TCP only, not UDP.
- Green means these checks found nothing. It doesn't prove the computer is secure.

## Tests

```bash
python3 test_fix.py        # simulated sessions and logs; sends no alerts
python3 live_check.py 60   # watch your real Claude sessions for 60 seconds
```

## Uninstall

```bash
systemctl --user stop access-watch.service
sudo systemctl --global disable access-watch.service
sudo rm /usr/local/bin/access-watch /etc/systemd/user/access-watch.service
```

## Licence

[MIT](LICENSE). This is an independent project, not affiliated with Anthropic.
