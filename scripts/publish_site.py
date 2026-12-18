"""Push only an allowlisted static-report directory using a repository-scoped deploy key."""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from export_site import export


def main():
    repository = os.environ['REPORT_REPOSITORY']
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
        raise ValueError('Invalid report repository')
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        site = root/'site'
        export(Path(os.environ.get('GITHUB_WORKSPACE', '.'))/'data', site)
        env = dict(os.environ)
        key = env.get('REPORT_DEPLOY_KEY')
        if key:
            key_path = root/'deploy-key'
            key_path.write_text(key + '\n')
            key_path.chmod(0o600)
            # GitHub host keys are supplied through the runner's system known_hosts / TOFU.
            env['GIT_SSH_COMMAND'] = 'ssh -i ' + str(key_path) + ' -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new'
            remote = 'git@github.com:' + repository + '.git'
        else:
            remote = 'https://github.com/' + repository + '.git'
        checkout = root/'checkout'
        subprocess.run(['git','clone','--depth','1',remote,str(checkout)], env=env, check=True)
        for path in checkout.iterdir():
            if path.name != '.git':
                if path.is_dir(): shutil.rmtree(path)
                else: path.unlink()
        for path in site.iterdir():
            if path.suffix != '.html' and path.name != '.nojekyll':
                raise ValueError('Unexpected export file')
            shutil.copy2(path,checkout/path.name)
        subprocess.run(['git','add','--all'], cwd=checkout, env=env, check=True)
        diff = subprocess.run(['git','diff','--cached','--quiet'], cwd=checkout, env=env)
        if diff.returncode == 0:
            print('Published report content is unchanged.')
            return
        if diff.returncode != 1:
            raise RuntimeError('Could not check report changes')
        subprocess.run(['git','-c','user.name=Investor Primer','-c','user.email=primer@users.noreply.github.com',
                        'commit','-m','Publish reviewed investor primers'], cwd=checkout, env=env, check=True)
        subprocess.run(['git','push','origin','HEAD:main'], cwd=checkout, env=env, check=True)


if __name__ == '__main__':
    main()