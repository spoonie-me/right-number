"""Try Right Number without Portable Computer: starts server.py and plays the model's part on the sample.
The links are typed in this script, so this shows the code, not what a model would choose."""
import json
import subprocess
import sys
from pathlib import Path

LINKS = [("N1", "same", ["T1:r1c2"]), ("N2", "same", ["T1:r2c2"]), ("N3", "same", ["T1:r1c3"]),
         ("N4", "same", ["T1:r1c1"]), ("N5", "same", ["T1:r2c1"]), ("N6", "not_from_a_table", [])]
call = {"name": "check_numbers", "arguments": {"name": "sample-report.md", "links": [
    {"number": n, "operation": o, "cells": c} for n, o, c in LINKS]}}
messages = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": call}]
server = Path(__file__).resolve().parent.parent / "server.py"
done = subprocess.run([sys.executable, str(server)], input="".join(json.dumps(m) + "\n" for m in messages),
                      capture_output=True, text=True, timeout=60)
reply = json.loads(done.stdout.splitlines()[-1])["result"]
if reply["isError"]:
    sys.exit(reply["content"][0]["text"])
out = json.loads(reply["content"][0]["text"])
for row in out["results"]:
    print(row["verdict"], "|", row["written"], "|", row["sentence"])
print("Report:", out["report_saved_to"])
