"""Print what the fixed logic says about your real Claude sessions when it changes. Read-only.
Usage: live_check.py [seconds]"""
import glob, importlib.machinery, importlib.util, os, sys, time
sys.dont_write_bytecode = True
l = importlib.machinery.SourceFileLoader("aw", os.path.join(os.path.dirname(os.path.abspath(__file__)), "access-watch"))
aw = importlib.util.module_from_spec(importlib.util.spec_from_loader("aw", l)); l.exec_module(aw)
chats, doubts, last, desk = {}, {}, None, None
end = time.time() + int((sys.argv[1:] or ["600"])[0])
while time.time() < end:
    _, flagged, mine, dpid = aw.processes()
    if dpid and (desk is None or desk.pid != dpid): desk = aw.DesktopApp(dpid)
    app = desk.update(time.time()) if dpid else "not running"
    versions = set()
    on, unsure = aw.remote_chats(chats, flagged, mine, doubts, versions)
    field = {d["pid"]: "missing" if "bridgeSessionId" not in d else "set" if d["bridgeSessionId"] else "null"
             for d in map(aw.load, glob.glob(aw.CLAUDE + "/sessions/*.json")) if "pid" in d}
    now = ("red" if on else "amber" if unsure else "green", field, sorted(mine), sorted(versions), unsure, app, (desk.serve, desk.bridge) if desk else None)
    if now != last:
        print(time.strftime("%T"), *now, flush=True); last = now
    time.sleep(1)
