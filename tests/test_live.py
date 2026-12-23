"""Each browser in a private HOME, all at the same time."""

import os
import pathlib
import shutil
import subprocess

import pytest

BROWSERS = ('chromium', 'vivaldi', 'firefox')


@pytest.fixture(scope='module')
def results(tmp_path_factory):
    work = tmp_path_factory.mktemp('live')
    script = pathlib.Path(__file__).with_name('live.sh')
    started = {
        name: subprocess.Popen([script, work, name], text=True,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               env={**os.environ, 'PORT': str(24911 + 10 * i)})
        for i, name in enumerate(BROWSERS) if shutil.which(name)}
    return {name: (p.communicate(timeout=90)[0], p.returncode) for name, p in started.items()}


@pytest.mark.parametrize('name', BROWSERS)
def test_browser(results, name):
    if name not in results:
        pytest.skip(f'{name} is not installed')
    output, code = results[name]
    print(output)
    assert code == 0 and 'ALL OK' in output
