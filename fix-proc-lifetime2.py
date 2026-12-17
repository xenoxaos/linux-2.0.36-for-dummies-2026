#!/usr/bin/env python3

from pathlib import Path
import re

pattern = re.compile(
    r'(?P<func>proc_net_register|proc_register_dynamic)'
    r'\s*\(\s*'
    r'(?P<args>[^,{};]+?,\s*)?'
    r'&\s*\(struct proc_dir_entry\)\s*'
    r'\{(?P<init>[^{}]*)\}\s*\)\s*;',
    re.S
)

total = 0

for p in sorted(Path(".").rglob("*.c")):
    original = p.read_text(errors="surrogateescape")

    def replace(m):
        func = m.group("func")
        args = m.group("args") or ""
        initializer = m.group("init").strip()

        return (
            "{\n"
            "\t\tstatic struct proc_dir_entry entry = {\n"
            f"\t\t\t{initializer}\n"
            "\t\t};\n"
            f"\t\t{func}({args}&entry);\n"
            "\t}"
        )

    modified, count = pattern.subn(replace, original)

    if not count:
        continue

    backup = Path(str(p) + ".pre-proc-lifetime2")

    if not backup.exists():
        backup.write_text(original, errors="surrogateescape")

    p.write_text(modified, errors="surrogateescape")

    print(f"{p}: fixed {count} entries")
    total += count

print(f"\nTotal entries fixed: {total}")
