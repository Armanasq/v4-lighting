#!/bin/sh
# The only part of V4 Lighting that runs as root. It accepts the job names below and nothing else.
# Exit codes: 1 failed, 2 wrong use, 3 unknown distribution.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH DEBIAN_FRONTEND=noninteractive
umask 022
RULES=/etc/udev/rules.d/70-v4-lighting.rules

fail() { echo "V4: $2" >&2; exit "$1"; }

[ "$(id -u)" = 0 ] || fail 2 "setup needs administrator rights"
[ $# -gt 0 ] || fail 2 "no job given"
for job; do
    case $job in
        access|remove-access|compiler|sound|numpy|tk) ;;
        *) fail 2 "unknown job: $job" ;;
    esac
done

reload_rules() {
    udevadm control --reload
    udevadm trigger --subsystem-match=hidraw --action=change
    udevadm settle --timeout=5 || true
}

allow_access() {
    # Only the light interfaces: keyboard 03 (no key data on it) and mousepad 00.
    # uaccess gives access to the person logged in at this computer, not to everyone.
    cat > "$RULES.new" <<'RULES'
# Installed by V4 Lighting. Remove it with: v4lighting.py --uninstall
SUBSYSTEM!="hidraw", GOTO="v4_end"
ATTRS{idVendor}=="1532", ATTRS{idProduct}=="0287", ENV{V4_LIGHTS}="03"
ATTRS{idVendor}=="1532", ATTRS{idProduct}=="0c02", ENV{V4_LIGHTS}="00"
ENV{V4_LIGHTS}=="03", ATTRS{bInterfaceNumber}=="03", TAG+="uaccess"
ENV{V4_LIGHTS}=="00", ATTRS{bInterfaceNumber}=="00", TAG+="uaccess"
LABEL="v4_end"
RULES
    mv "$RULES.new" "$RULES"
    reload_rules
}

# install <apt> <dnf> <pacman> <zypper>: package names for each system
install() {
    if command -v apt-get >/dev/null; then
        # Wait for another installer to finish, and refresh the package list only if needed.
        apt="apt-get -o DPkg::Lock::Timeout=120 -y"
        $apt install $1 || { $apt update && $apt install $1; } || fail 1 "apt could not install $1"
    elif command -v dnf >/dev/null; then
        dnf -y install $2 || fail 1 "dnf could not install $2"
    elif command -v pacman >/dev/null; then
        pacman -S --noconfirm --needed $3 || fail 1 "pacman could not install $3"
    elif command -v zypper >/dev/null; then
        zypper --non-interactive install $4 || fail 1 "zypper could not install $4"
    else
        fail 3 "Install the equivalent of these Debian packages: $1"
    fi
}

for job; do
    case $job in
        access) allow_access ;;
        remove-access) rm -f "$RULES"; reload_rules ;;
        compiler) install "gcc libc6-dev" "gcc glibc-devel" "gcc" "gcc glibc-devel" ;;
        sound) install "pulseaudio-utils" "pulseaudio-utils" "libpulse" "pulseaudio-utils" ;;
        numpy) install "python3-numpy" "python3-numpy" "python-numpy" "python3-numpy" ;;
        tk) install "python3-tk" "python3-tkinter" "tk" "python3-tk" ;;
    esac
done
