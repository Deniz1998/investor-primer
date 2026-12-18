"""Restore the latest non-expired state artifact; fail closed on API/network errors."""
import io
import json
import os
import subprocess
import zipfile
from pathlib import Path


def main():
    repository = os.environ["GITHUB_REPOSITORY"]
    result = subprocess.run(["gh", "api", "repos/" + repository + "/actions/artifacts?name=primer-state&per_page=100"],
                            check=True, capture_output=True)
    artifacts = [a for a in json.loads(result.stdout)["artifacts"] if not a["expired"]]
    destination = Path(os.environ["GITHUB_WORKSPACE"]) / "data"
    if not artifacts:
        bootstrap = os.environ.get('BOOTSTRAP_RELEASE_TAG')
        if bootstrap:
            with __import__('tempfile').TemporaryDirectory() as temp:
                subprocess.run(['gh','release','download',bootstrap,'--repo',repository,
                                '--pattern','primer-state.zip','--dir',temp], check=True)
                destination.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(Path(temp)/'primer-state.zip') as archive:
                    for member in archive.infolist():
                        target = (destination/member.filename).resolve()
                        if destination.resolve() not in target.parents or (member.external_attr >> 16) & 0o170000 == 0o120000:
                            raise ValueError('Unsafe bootstrap archive path')
                    archive.extractall(destination)
            if not (destination/'evidence.sqlite').exists():
                raise ValueError('Bootstrap archive has no database')
            print('Restored private bootstrap release', bootstrap)
            return
        if os.environ.get("ALLOW_EMPTY_STATE") != "true":
            raise RuntimeError("No retained state artifact. Set ALLOW_EMPTY_STATE=true for the first run, then remove it.")
        destination.mkdir(parents=True, exist_ok=True)
        print("Explicit first-run bootstrap; no prior state found.")
        return
    artifact = max(artifacts, key=lambda a: a["created_at"])
    download = subprocess.run(["gh", "api", "repos/" + repository + "/actions/artifacts/" + str(artifact["id"]) + "/zip"],
                              check=True, capture_output=True)
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(download.stdout)) as archive:
        for member in archive.infolist():
            target = (destination / member.filename).resolve()
            if destination.resolve() not in target.parents:
                raise ValueError("Unsafe archive path")
            if (member.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Archive symlink blocked")
        archive.extractall(destination)
    if not (destination / "evidence.sqlite").exists():
        raise ValueError("Retained artifact has no database; refusing silent reset")
    print("Restored artifact", artifact["id"], "created", artifact["created_at"])


if __name__ == "__main__":
    main()