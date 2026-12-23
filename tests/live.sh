#!/bin/bash
# Run live_checks.py against a real browser in a private HOME: live.sh WORKDIR chromium|vivaldi|firefox
set -eu
here=$(cd "$(dirname "$0")" && pwd); work=$(realpath -m "$1")/$2; which=$2
rm -rf "$work"; mkdir -p "$work/run"; chmod 700 "$work/run"; cd "$work"
export HOME=$work XDG_RUNTIME_DIR=$work/run XDG_CONFIG_HOME=$work/.config
unset WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
mkdir -p .config/chromium .config/vivaldi profile site
for p in a b c d; do echo "<title>Page $p</title>$p" > site/$p.html; done
port=${PORT:-24911}; bidi=$((port + 1))
python3 -m http.server -b 127.0.0.1 -d site "$port" >http.log 2>&1 & pids=$!
# Stop every process that has this private HOME (a browser leaves helpers behind).
ours() { grep -lzxF "HOME=$work" /proc/[0-9]*/environ 2>/dev/null | cut -d/ -f3 | grep -vx -e $$ -e "$BASHPID" || true; }
cleanup() {
  kill $pids 2>/dev/null || true
  for sig in TERM TERM KILL; do p=$(ours); [ -z "$p" ] && break; kill -$sig $p 2>/dev/null || true; sleep 0.7; done
}
trap cleanup EXIT
zt install >install.log
u=http://127.0.0.1:$port
pages=("$u/a.html" "$u/b.html" "$u/c.html?secret=1" "$u/a.html")
if [ "$which" = firefox ]; then
  firefox --headless --no-remote --profile "$work/profile" --remote-debugging-port "$bidi" "${pages[@]}" >browser.log 2>&1 & pids="$pids $!"
  for _ in $(seq 150); do grep -q 'BiDi listening' browser.log && break; sleep 0.1; done
  python3 "$here/install_addon.py" "$bidi" .local/share/zerotab/ext >addon.log
else
  # Not xvfb-run -a: two of them at the same time can take the same display.
  Xvfb -displayfd 3 -screen 0 1280x800x24 -nolisten tcp 3>display 2>xvfb.log & pids="$pids $!"
  for _ in $(seq 100); do [ -s display ] && break; sleep 0.1; done
  DISPLAY=:$(cat display); export DISPLAY
  "$which" --no-first-run --no-default-browser-check --ozone-platform=x11 \
    --load-extension="$work/.local/share/zerotab/ext" "${pages[@]}" >browser.log 2>&1 & pids="$pids $!"
fi

for _ in $(seq 300); do [ -n "$(zt ls)" ] && break; sleep 0.1; done
sleep 3; zt ls
export BASE=$u
python "$here/live_checks.py"
