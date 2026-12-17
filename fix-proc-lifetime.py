#!/usr/bin/env python3

from pathlib import Path
import re

pattern = re.compile(
    r'proc_register\s*\(\s*'
    r'([^,\n]+?)\s*,\s*'
    r'&\s*\(struct proc_dir_entry\)\s*'
    r'\{([^{}]*)\}\s*\)\s*;',
    re.S
)

total = 0

for p in sorted(Path(".").rglob("*.c")):
    original = p.read_text(errors="surrogateescape")

    def replace(m):
        parent = m.group(1).strip()
        initializer = m.group(2).strip()

        return (
            "{\n"
            "\t\tstatic struct proc_dir_entry entry = {\n"
            f"\t\t\t{initializer}\n"
            "\t\t};\n"
            f"\t\tproc_register({parent}, &entry);\n"
            "\t}"
        )

    modified, count = pattern.subn(replace, original)

    if not count:
        continue

    backup = Path(str(p) + ".pre-proc-lifetime")

    if not backup.exists():
        backup.write_text(original, errors="surrogateescape")

    p.write_text(modified, errors="surrogateescape")

    print(f"{p}: fixed {count} entries")
    total += count

print(f"\nTotal entries fixed: {total}")
