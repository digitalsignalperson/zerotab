# zerotab

Python access to the extension API of a running Vivaldi, Chromium, Chrome or Firefox. An
extension runs the calls that a native messaging host sends.

    uv tool install .        # the command `zt` (again after a change: --reinstall)
    zt install               # copies the host and extension, and says how to load it
    zt ls                    # the connected browsers

## Python

`zt console` opens IPython with the browser as `b`; `zt run script.py` runs a file with it.

    b.tabs.query(audible=True)                 # keyword arguments become the last {object}
    b.tabs.move([12, 15], index=-1)
    b.windows.create(tabId=12)
    b.bookmarks.create(parentId='1', title='Audio')
    b.history.search(text='sokol', startTime=0, maxResults=20)
    b.history.getVisits(url='https://example.org/')
    pathlib.Path('page.png').write_bytes(b.screenshot())     # the visible tab of a window

    for tab in b.tabs.query():
        print(tab.id, tab.title, tab.url)

`b` has the namespaces `tabs`, `windows`, `tabGroups`, `bookmarks`, `sessions` and `history`, with
the names and arguments of the
[WebExtensions API](https://developer.mozilla.org/en-US/docs/Mozilla/Add-ons/WebExtensions/API).
`b.tabs.<Tab>` completes from the browser. From an own project: `import zerotab;
b = zerotab.connect('vivaldi')`.

## Let an AI organize

    zt dump --prompt > dump.txt   # tabs, groups, bookmarks, and how to write a plan
    zt apply plan.jsonl           # checks it, shows it, asks, makes a backup, runs it

`apply` refuses the whole plan when a tab or bookmark in it changed since the dump, when a call
is not in the list `CALLS` of `plan.py`, or when an address is not http or https. There is no
automatic undo; the backup in `~/.local/state/zerotab` has every address and bookmark.
The dump leaves out `?query`, `#fragment` (they can hold secrets) and private windows.

An agent that runs as you on this machine can use `zt run -` directly, without these checks.

## How it works

    zt or your script -> Unix socket -> host.py (the browser starts it) -> ext/bg.js -> browser API

- `ext/bg.js`: one generic handler: `{"call": "tabs.move", "args": [...]}`.
- `host.py`: passes requests on. It runs from `~/.local/share/zerotab`, not from this repo.
- `api.py`: `b`. `plan.py`: dump and apply. `cli.py`: `zt`.

## Limits

- Each program that runs as you can use the socket (`$XDG_RUNTIME_DIR/zerotab`, mode 0600),
  and so read the history and take pictures of pages.
- Screenshots need the permission for all sites. The extension has no `scripting` permission, so
  it cannot read or change pages. A screenshot shows only the active tab of a window, and the
  browser refuses its own internal pages.
- Vivaldi 8.2 accepts tab groups but its tab bar does not show them; `apply` refuses them there.
  Its stacks and workspaces are not in the dump.
- Firefox release builds drop an unsigned add-on at a restart.
- There are no events: the API is calls and replies.

## Test

    uv run pytest                                      # all; needs the browsers and Xvfb
    uv run pytest -k plan                              # without a browser
