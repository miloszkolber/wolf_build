"""Heroic's Debian launcher is updated by replacing the image."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def main():
    home = Path.home()
    directory = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "heroic"
    path = directory / "config.json"
    if path.is_symlink():
        raise ValueError("Refusing to replace a linked Heroic config")
    if path.exists():
        config = json.loads(path.read_text())
    else:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Heroic v0 merges defaults except for these derived prefix paths.
        prefixes = home / "Games/Heroic/Prefixes"
        config = {"version": "v0", "defaultSettings": {
            "defaultWinePrefixDir": str(prefixes),
            "winePrefix": str(prefixes / "shared"),
        }}
    settings = config["defaultSettings"]
    if settings.get("checkForUpdatesOnStartup") is False:
        return
    settings["checkForUpdatesOnStartup"] = False
    with NamedTemporaryFile("w", dir=directory, delete=False) as output:
        temporary = Path(output.name)
        try:
            json.dump(config, output, indent=2)
            output.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
