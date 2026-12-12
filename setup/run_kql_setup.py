"""Runs every control command in analytics/01-setup.kql against the Data Explorer database.
Commands are separated by blank lines; // comment lines are ignored."""
import pathlib

import bbtools

text = (pathlib.Path(__file__).resolve().parent.parent / "analytics" / "01-setup.kql").read_text(encoding="utf-8")
lines = [l for l in text.splitlines() if not l.lstrip().startswith("//")]
commands = [c.strip() for c in "\n".join(lines).split("\n\n") if c.strip()]
for command in commands:
    bbtools.kql_mgmt(command)
    print("ok:", command.splitlines()[0][:90])
