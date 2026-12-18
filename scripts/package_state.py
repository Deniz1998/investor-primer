"""Create an allowlisted private state archive, never include local secrets or deploy keys."""
import argparse
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from primer.pipeline import locked
from primer.store import Store


def package(root, destination):
    root = Path(root).resolve()
    destination = Path(destination).resolve()
    with locked(root):
        store = Store(root)
        try:
            restored = store.verify_restore()
        finally:
            store.close()
        files = [p for p in root.iterdir() if p.is_file() and p.suffix in ('.sqlite','.json','.jsonl')]
        for directory in ('snapshots','discovery','requests','public'):
            files.extend(p for p in (root/directory).rglob('*') if p.is_file())
        files = [p for p in files if not p.is_symlink() and p != destination]
        with zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED) as archive:
            for path in files:
                archive.write(path, str(path.relative_to(root)))
        return {'archive': str(destination), 'files': len(files), 'restore_check': restored,
                'scope': 'Private research state only; no .env, deploy keys, process files or logs.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    print(json.dumps(package(args.data,args.output),indent=2))