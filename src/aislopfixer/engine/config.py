"""``.aislopfixer.toml`` — per-project settings, all optional.

```toml
ignore = ["legacy/**", "src/stories/**"]   # globs, relative to the project root
pages = ["app/(marketing)"]                 # measure only this site inside the repo
disable = ["copy.stock_headings"]           # findings this project does not want
```
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field

FILENAME = ".aislopfixer.toml"


@dataclass
class Config:
    ignore: tuple[str, ...] = ()
    pages: tuple[str, ...] = ()
    disable: frozenset[str] = field(default_factory=frozenset)
    error: str = ""


def load_config(root: str) -> Config:
    path = os.path.join(root, FILENAME)
    if not os.path.isfile(path):
        return Config()
    try:
        with open(path, "rb") as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return Config(error=f"{FILENAME}: {exc}")

    def strings(key: str) -> tuple[str, ...]:
        v = data.get(key, [])
        if isinstance(v, str):
            v = [v]
        return tuple(str(x) for x in v if isinstance(x, str))

    return Config(ignore=strings("ignore"), pages=strings("pages"),
                  disable=frozenset(strings("disable")))
