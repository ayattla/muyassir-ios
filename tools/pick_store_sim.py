#!/usr/bin/env python3
"""Print the UDID of the first simulator whose name contains one of the arguments (newest iOS first)."""
import json, re, subprocess, sys
d = json.loads(subprocess.run(["xcrun", "simctl", "list", "devices", "available", "-j"],
                              capture_output=True, text=True).stdout)["devices"]
c = [(k, x) for k, v in d.items() if "iOS" in k for x in v]
c.sort(key=lambda kx: [int(n) for n in re.findall(r"\d+", kx[0].split("iOS")[-1])])
for w in sys.argv[1:]:
    m = [x for k, x in c if w in x["name"]]
    if m:
        print(m[-1]["udid"])
        break
