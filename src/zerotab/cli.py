"""The command `zt`."""

import argparse
import pathlib
import sys

import zerotab
from zerotab import plan


def names(args):
    return {'b': zerotab.connect(args.browser), 'zerotab': zerotab}


def cmd_console(args):
    import IPython
    space = names(args)
    print(f'b = {space["b"]}    try: b.tabs.query(active=True)    b.<Tab> completes')
    IPython.start_ipython(argv=['--no-banner'], user_ns=space)


def cmd_run(args):
    text = sys.stdin.read() if args.script == '-' else pathlib.Path(args.script).read_text()
    exec(compile(text, args.script, 'exec'), {'__name__': '__main__', **names(args)})


def cmd_ls(args):
    for browser in zerotab.browsers():
        print(f'{browser.name}: {len(browser.tabs.query())} tabs')


def cmd_dump(args):
    state = plan.read_state(zerotab.connect(args.browser))
    name = plan.save_state(state, 'dump')
    if args.prompt:
        print(plan.prompt(state, name))
    print(plan.render(state, name, args.full_urls), end='')


def cmd_apply(args):
    text = sys.stdin.read() if args.plan == '-' else pathlib.Path(args.plan).read_text()
    old, steps = plan.load(text)
    browser = zerotab.connect(args.browser or old['browser'])
    if browser.name != old['browser']:
        raise plan.PlanError(f'the dump is of {old["browser"]}, not of {browser.name}: dump again')
    state = plan.read_state(browser)
    if problems := plan.check(steps, old, state):
        raise plan.PlanError('nothing was changed:\n  ' + '\n  '.join(problems))
    items = plan.index(state)
    for _, step in steps:
        print(plan.describe(step, items))
    deletes = sum(step['call'] in plan.DELETES for _, step in steps)
    print(f'\n{len(steps)} steps, {deletes} of them close or delete (!!)')
    if not args.yes:
        if args.plan == '-' or not sys.stdin.isatty():
            raise plan.PlanError('nothing was changed: give --yes, or run it in a terminal')
        if input('Run it? [y/N] ').strip().lower() != 'y':
            raise plan.PlanError('nothing was changed')
    print(f'backup: {plan.STATE / plan.save_state(state, "backup")}.json')
    plan.run(browser, steps)
    print(f'done: {len(steps)} steps')


def cmd_install(args):
    from zerotab.install import install
    install()


def main():
    parser = argparse.ArgumentParser(prog='zt', description='The browser extension API from Python.')
    parser.add_argument('-b', '--browser', default='', help='a browser of `zt ls`; the start is enough')
    sub = parser.add_subparsers(required=True, metavar='COMMAND')

    def command(name, run, text):
        p = sub.add_parser(name, help=text, description=text)
        p.set_defaults(run=run)
        return p

    command('console', cmd_console, 'an IPython console with the browser as `b`')
    p = command('run', cmd_run, 'run a Python script with the browser as `b`')
    p.add_argument('script', help='a file, or - for stdin')
    p = command('dump', cmd_dump, 'print tabs and bookmarks as text')
    p.add_argument('--prompt', action='store_true', help='put instructions for an AI first')
    p.add_argument('--full-urls', action='store_true', help='keep ?query and #fragment')
    p = command('apply', cmd_apply, 'check a plan of an AI, show it, ask, back up, run it')
    p.add_argument('plan', help='a JSON Lines file, or - for stdin')
    p.add_argument('--yes', action='store_true', help='do not ask')
    command('ls', cmd_ls, 'list the connected browsers')
    command('install', cmd_install, 'copy the host and the extension, and register the host')
    args = parser.parse_args()
    try:
        args.run(args)
    except (zerotab.Error, plan.PlanError, OSError) as err:
        sys.exit(f'zt: {err}')
