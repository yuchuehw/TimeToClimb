"""Module entrypoint to run the CLI with a sensible default input file.

Behavior:
- If the user passes -i/--input on the command line, respect it.
- Otherwise search the repository `data/` directory for the first data file and use it as --input.
- If nothing is found in `data/`, fall back to `data/samples/sample_input.json`.

This allows: `python -m wing_sizing` to run with defaults but still supports explicit `--input`.
"""
from __future__ import annotations
import os
import sys
import glob

from .cli import main as cli_main


def find_first_data_file() -> str | None:
    # Project root is the parent directory of this package
    pkg_dir = os.path.dirname(__file__)
    project_root = os.path.abspath(os.path.join(pkg_dir, '..'))
    data_dir = os.path.join(project_root, 'data')
    if not os.path.isdir(data_dir):
        return None
    # Find any file under data (non-recursive first: files directly in data)
    # then look recursively in subfolders if none found.
    candidates = []
    for entry in os.listdir(data_dir):
        path = os.path.join(data_dir, entry)
        if os.path.isfile(path):
            candidates.append(path)
    if not candidates:
        # recursive search for typical data files
        pattern = os.path.join(data_dir, '**', '*.*')
        candidates = [p for p in glob.glob(pattern, recursive=True) if os.path.isfile(p)]
    candidates.sort()
    return candidates[0] if candidates else None


def _main():
    # Build argv for cli.main (it expects a list similar to sys.argv[1:])
    orig_args = sys.argv[1:]
    # If user provided -i or --input explicitly, just pass through
    if any(a in ('-i', '--input') for a in orig_args):
        return cli_main(orig_args)

    # Otherwise, try to find a data file
    chosen = find_first_data_file()
    if chosen is None:
        # fallback to packaged sample
        pkg_dir = os.path.dirname(__file__)
        project_root = os.path.abspath(os.path.join(pkg_dir, '..'))
        chosen = os.path.join(project_root, 'data', 'samples', 'sample_input.json')
    # Inform the user
    print(f"Using input file: {chosen}")
    new_args = ['--input', chosen] + orig_args
    return cli_main(new_args)


if __name__ == '__main__':
    raise SystemExit(_main())

