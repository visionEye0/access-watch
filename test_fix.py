"""Test the fixed access-watch on simulated Claude sessions, next to the installed one. Sends no alerts."""
import importlib.machinery, importlib.util, json, os, pty, shutil, subprocess, sys, tempfile, time, types
from datetime import datetime, timezone
sys.dont_write_bytecode = True
def mod(name, path):
    l = importlib.machinery.SourceFileLoader(name, path)
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, l)); l.exec_module(m); return m
new = mod("new", os.path.join(os.path.dirname(os.path.abspath(__file__)), "access-watch"))
ts = lambda: datetime.now(timezone.utc).isoformat()
SYS = lambda c: {"type": "system", "timestamp": ts(), "content": c}
CMD = lambda: SYS("<command-name>/remote-control</command-name>\n  <command-message>x")
GONE = lambda: SYS("<local-command-stdout>Remote Control disconnected.</local-command-stdout>")
MSG = lambda: {"type": "user", "timestamp": ts(), "message": {"content": "hi"}}
URL = lambda u: {"type": "attachment", "timestamp": ts(), "attachment": {"type": "remote_session_change", "url": u}}
BR = lambda: {"type": "bridge-session", "bridgeSessionId": "x"}
NO, COLOR = object(), ("green", "amber", "red")
clock, wall = [1000.0], [time.time()]
new.time = types.SimpleNamespace(monotonic=lambda: clock[0], strftime=time.strftime,
    time=lambda: wall[0], mktime=time.mktime, strptime=time.strptime)
alerts = []
new.alert = lambda title, body: alerts.append(title)
class Row:
    def property_get_bool(self, _): return False
    def property_set_bool(self, *_): pass
class Watch(new.Watch):
    """The real check() and display() without tray, network, login or real process input."""
    def __init__(self, flagged=(), chats=(), desktop=None):
        self.last, self.first, self.level, self.owners, self.session_ids = {}, True, 0, {}, None
        self.sessions, self.chats, self.doubts, self.versions, self.test = [], {}, {}, set(), None
        self.desktop = None; new.run = lambda *_: "9.9"
        self.rows, self.text = {f"issue{n}": Row() for n in range(4)}, {}
        new.sockets, new.login_list = lambda _: (set(), []), lambda: []
        new.processes = lambda: ({}, set(flagged), set(chats), desktop)
    def show(self, name, text, level=None): self.text[name] = text
    def set_level(self, level): self.level = level
    def after(self, seconds): clock[0] += seconds; self.check(); return COLOR[self.level]
real_processes = new.processes
bad = 0
def expect(name, got, want):
    global bad
    bad += got != want
    print(f"{'PASS' if got == want else 'FAIL'}  {name:58} {got}" + ("" if got == want else f"  (wanted {want})"))
def home(*sessions):
    """sessions: (pid, session id, field, log[, version])"""
    t = tempfile.mkdtemp(dir=base); os.makedirs(t + "/sessions"); os.makedirs(t + "/projects/p")
    for pid, sid, field, log, *v in sessions:
        d = {"pid": pid, "sessionId": sid, "startedAt": (time.time() - 60) * 1000, "cwd": "/x/demo", "version": (v or ["1.0"])[0]}
        if field is not NO: d["bridgeSessionId"] = field
        json.dump(d, open(f"{t}/sessions/{pid}.json", "w"))
        with open(f"{t}/projects/p/{sid}.jsonl", "w") as f: f.writelines(json.dumps(r) + "\n" for r in log)
    new.CLAUDE, new.SEEN = t, t + "/seen"
    return t
base = tempfile.mkdtemp(); me = os.getpid(); parent = os.getppid()
try:
    print("-- basic behaviour (after 1 s, then after 10 s)")
    for name, field, log, flag, want in [
        ("never used", NO, [MSG()], (), "green green"),
        ("connected", "x", [CMD(), BR()], (), "red red"),
        ("connected, chat log silent", "x", [MSG()], (), "red red"),
        ("disconnected (the original bug)", None, [CMD(), BR(), URL("u"), BR(), CMD(), GONE()], (), "green green"),
        ("disconnected, then a message", None, [CMD(), BR(), CMD(), GONE(), URL(None)], (), "green green"),
        ("started with --rc", None, [MSG()], (me,), "red red"),
        ("field gone, log says on", NO, [CMD(), BR()], (), "red red"),
        ("field gone, log says disconnected", NO, [CMD(), BR(), CMD(), GONE()], (), "green green"),
    ]:
        home((me, "s", field, log)); w = Watch(flag, (me,)); expect(name, w.after(1) + " " + w.after(10), want)
    print("-- safeguard 1: the signals disagree")
    home((me, "s", None, [CMD(), BR(), URL("u")])); w = Watch((), (me,))
    expect("field empty but log says connected", w.after(1) + " " + w.after(10), "green amber")
    expect("  menu line", w.text["claude"], "Claude Remote Control:  Can't confirm")
    home((me, "s", None, [CMD(), BR()]), (parent, "s", "x", [CMD(), BR()])); w = Watch((), (me, parent))
    expect("two windows sharing a chat, one connected", w.after(1) + " " + w.after(10), "red red")
    expect("  no doubt raised about the other", sum("doubt" in k for k in w.last), 0)
    print("-- safeguard 2: Claude runs but its session can't be read")
    home(); w = Watch((), (me,)); expect("no session file", w.after(1) + " " + w.after(10), "green amber")
    t = home((me, "s", NO, [MSG()])); open(f"{t}/sessions/{me}.json", "w").write("{broken"); w = Watch((), (me,))
    expect("damaged session file", w.after(1) + " " + w.after(10), "green amber")
    json.dump({"pid": me, "sessionId": "s"}, open(f"{t}/sessions/{me}.json", "w")); expect("  readable again", w.after(5), "green")
    exe = base + "/claude"; shutil.copy(os.path.realpath("/bin/bash"), exe)
    m, s = pty.openpty()
    def child():
        os.setsid(); import fcntl, termios; fcntl.ioctl(s, termios.TIOCSCTTY, 0)
    p = subprocess.Popen(["claude", "--norc", "-c", "read -t 20 <> <(:); :"], executable=exe, stdin=s, preexec_fn=child)
    q = subprocess.Popen(["claude", "--norc", "-c", "read -t 20 <> <(:); :"], executable=exe, stdin=subprocess.DEVNULL, start_new_session=True)
    time.sleep(.3); found = real_processes()[2]
    expect("both dummy processes are running", (p.poll(), q.poll()), (None, None))
    p.kill(); q.kill(); p.wait(); q.wait()
    expect("real process in a terminal is noticed", p.pid in found, True)
    expect("real process without a terminal is ignored", q.pid in found, False)
    print("-- safeguard 3: Claude Code was updated")
    t = home((me, "s", NO, [MSG()], "1.0")); w = Watch((), (me,)); alerts.clear(); w.after(1)
    expect("first run stays quiet", alerts, [])
    d = json.load(open(f"{t}/sessions/{me}.json")); d["version"] = "2.0"; json.dump(d, open(f"{t}/sessions/{me}.json", "w"))
    w.after(5); w.after(5); w.after(100); expect("new version alerts once", alerts, ["New Claude version"])
    alerts.clear(); Watch((), (me,)).after(1); expect("still quiet after a restart", alerts, [])
    print("-- Claude desktop app")
    home(); logs = base + "/logs/"; os.makedirs(logs); new.DESKTOP = logs
    wall[0] = time.time(); new.started = lambda pid: wall0 - 100
    wall0 = wall[0]
    def log(name, *lines, at=0, mode="a"):
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(wall0 + at))
        with open(logs + name, mode) as f: f.writelines(f"{stamp}{'.123' if name[0] == 'r' else ''} [info] {l}\n" for l in lines)
    STATE = lambda a, b: f"state {a} \u2192 {b} trigger=gate intent=default served=0"
    T = "[remote-tools-device] "
    def fresh(serve="off"):
        log("remote-control.log", STATE("pending", serve), mode="w"); log("main.log", "app start", mode="w")
        wall[0] = wall0; return Watch(desktop=me)
    w = Watch(); expect("app not running", (w.after(1), w.text["desktop"]), ("green", "Claude desktop:  Not running"))
    w = fresh(); log("main.log", T + "authenticated")
    expect("linked but idle", (w.after(1), w.text["desktop"]), ("green", "Claude desktop:  Linked, idle"))
    log("main.log", T + "served get_device_info"); expect("routine device check ignored", w.after(5), "green")
    log("main.log", T + "served device_list_dir"); expect("remote request handled", w.after(5), "red")
    wall[0] += 200; expect("  still red 200 s later", w.after(5), "red")
    wall[0] += 110; expect("  clears after 5 minutes", w.after(5), "green")
    w = fresh(); w.after(1); log("remote-control.log", STATE("off", "serving")); got = w.after(5)
    log("remote-control.log", STATE("serving", "off")); expect("folder sharing on, then off", got + " " + w.after(5), "red green")
    expect("folder sharing paused", fresh("paused").after(1), "amber")
    expect("unknown sharing state", fresh("somethingnew").after(1), "amber")
    w = fresh(); log("main.log", "[remote-control] bridge_state: connected"); expect("Code session link seen in log", w.after(1), "amber")
    log("main.log", "[remote-control] bridge_state: failed (x)"); expect("  link reported as failed", w.after(5), "green")
    w = fresh(); log("main.log", T + "served device_list_dir", at=-500); expect("activity from before app start ignored", w.after(1), "green")
    w = fresh(); w.after(1); os.rename(logs + "main.log", logs + "main1.log"); log("main.log", T + "served device_list_dir")
    expect("app switches to a new log file", w.after(5), "red")
    w = fresh(); log("remote-control.log", "nothing useful", mode="w"); expect("log wording changed", w.after(1), "amber")
    w = fresh(); os.remove(logs + "main.log"); expect("log missing", w.after(1), "amber")
finally:
    shutil.rmtree(base)
print("FAILED:" if bad else "All passed", bad or "")
sys.exit(bool(bad))
