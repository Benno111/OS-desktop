#!/bin/sh
set -eu

if [ -z "${DISPLAY:-}" ]; then
    echo "OS8 Desktop needs an X11 display." >&2
    exit 1
fi
if ! command -v xfwm4 >/dev/null 2>&1; then
    echo "Install xfwm4 to run the OS8 Desktop session." >&2
    exit 1
fi
if [ -z "${DBUS_SESSION_BUS_ADDRESS:-}" ] && command -v dbus-run-session >/dev/null 2>&1; then
    exec dbus-run-session -- "$0" "$@"
fi

export XDG_CURRENT_DESKTOP=OS8
export XDG_SESSION_DESKTOP=os8
export XDG_SESSION_TYPE=x11
export OS8_SESSION=1
if [ -n "${DBUS_SESSION_BUS_ADDRESS:-}" ] &&
        command -v dbus-update-activation-environment >/dev/null 2>&1; then
    dbus-update-activation-environment DISPLAY XAUTHORITY XDG_CURRENT_DESKTOP \
        XDG_SESSION_DESKTOP XDG_SESSION_TYPE || true
fi
xfwm4 --compositor=off &
window_manager=$!
@OS8_DESKTOP@ &
desktop=$!
cleanup() {
    kill "$desktop" "$window_manager" 2>/dev/null || true
    wait "$desktop" "$window_manager" 2>/dev/null || true
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
while kill -0 "$desktop" 2>/dev/null && kill -0 "$window_manager" 2>/dev/null; do
    sleep 1
done
if ! kill -0 "$window_manager" 2>/dev/null; then
    wait "$window_manager"
    exit 1
fi
wait "$desktop"
