"""Copy the host and the extension to ~/.local/share/zerotab and register the host.

It is a copy, so that a change in the repo reaches the browser only with `zt install`.
"""

import base64
import hashlib
import json
import os
import pathlib
import shutil

NAME = 'zerotab'
CHROMIUM_DIRS = ('chromium', 'google-chrome', 'vivaldi')


def chromium_id(manifest):
    """The extension id that the `key` of the manifest pins."""
    digest = hashlib.sha256(base64.b64decode(manifest['key'])).hexdigest()[:32]
    return ''.join(chr(ord('a') + int(d, 16)) for d in digest)


def install():
    home = pathlib.Path.home()
    source, share = pathlib.Path(__file__).parent, home / '.local/share' / NAME
    shutil.copytree(source / 'ext', share / 'ext', dirs_exist_ok=True)
    shutil.copy(source / 'host.py', share / 'host.py')
    (share / 'host.py').chmod(0o755)
    manifest = json.loads((share / 'ext/manifest.json').read_text())
    firefox_id = manifest['browser_specific_settings']['gecko']['id']
    base = {'name': NAME, 'description': NAME, 'path': str(share / 'host.py'), 'type': 'stdio'}
    origin = {'allowed_origins': [f'chrome-extension://{chromium_id(manifest)}/']}
    config = pathlib.Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    targets = [(config / d / 'NativeMessagingHosts', origin)
               for d in CHROMIUM_DIRS if (config / d).is_dir()]
    targets.append((home / '.mozilla/native-messaging-hosts', {'allowed_extensions': [firefox_id]}))
    for folder, allowed in targets:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f'{NAME}.json').write_text(json.dumps(base | allowed, indent=2) + '\n')
        print(f'registered: {folder / NAME}.json')
    print(f'\nLoad the extension folder {share / "ext"} (after an update: reload it)\n'
          '  Vivaldi, Chromium: chrome://extensions, Developer mode, Load unpacked\n'
          '  Firefox: about:debugging, This Firefox, Load Temporary Add-on (until a restart)')
