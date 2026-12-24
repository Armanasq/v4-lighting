#!/bin/sh
# The only part of V4 Lighting that runs as root. It accepts the job names below and nothing else.
# With --check first, it only says whether the jobs are possible here. That needs no password.
# Exit codes: 1 failed, 2 wrong use, 3 unknown distribution, 4 not possible on this system,
#             5 worked, but only counts after a restart.
#
# Everything is inside functions and main is called on the last line, so the shell has read the
# whole file before it does anything. Updating the app meanwhile can't change what root runs.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
DEBIAN_FRONTEND=noninteractive
NEEDRESTART_MODE=l       # Ubuntu: only list the services it would restart
ZYPP_LOCK_TIMEOUT=120
LC_ALL=C.UTF-8           # setup.py recognizes messages in English
export PATH DEBIAN_FRONTEND NEEDRESTART_MODE ZYPP_LOCK_TIMEOUT LC_ALL
unset LANGUAGE
umask 022
RULES=/etc/udev/rules.d/70-v4-lighting.rules
# The one list of what may be opened: vendor, product, interface, name in the app. setup.py reads it too.
# Only interfaces that carry lighting and nothing else. The others report keys and movement and stay closed.
LIGHTS='
1532 0287 03 keyboard         Razer BlackWidow V4
1532 0c02 00 pad              Razer Goliathus Extended Chroma
1038 113a 00 laptop-keyboard  SteelSeries KLC in MSI laptops
1038 1146 00 laptop-bar       SteelSeries ALC in MSI laptops
'

fail() { echo "V4: $2" >&2; exit "$1"; }

# Which package manager is the system's own? Another one can be installed as an ordinary program.
find_manager() {
    ID='' ID_LIKE=''
    [ ! -r /etc/os-release ] || . /etc/os-release
    # Image-based systems may hide it, but the names of the packages stay the same.
    if command -v transactional-update >/dev/null; then manager=zypper; return; fi
    if command -v rpm-ostree >/dev/null; then manager=dnf; return; fi
    for name in $ID $ID_LIKE; do
        case $name in
            debian|ubuntu) manager=apt-get ;;
            fedora|rhel|centos) manager=dnf ;;
            arch) manager=pacman ;;
            suse|opensuse*) manager=zypper ;;
            *) continue ;;
        esac
        ! command -v "$manager" >/dev/null || return 0
    done
    for manager in apt-get dnf pacman zypper; do
        ! command -v "$manager" >/dev/null || return 0
    done
    manager=
}

packages() {  # job -> package names here
    case "$manager $1" in
        "pacman compiler") echo gcc ;;
        "dnf compiler"|"zypper compiler") echo gcc glibc-devel ;;
        *" compiler") echo gcc libc6-dev ;;
        "pacman sound") echo libpulse ;;
        *" sound") echo pulseaudio-utils ;;
        "pacman numpy") echo python-numpy ;;
        *" numpy") echo python3-numpy ;;
        "pacman tk") echo python tk ;;
        "dnf tk") echo python3-tkinter ;;
        *" tk") echo python3-tk ;;
    esac
}

# Refuse before anything is changed. Runs without root too, so it uses no other programs.
check() {
    names=
    for job; do
        case $job in
            access|remove-access) ;;
            compiler|sound|numpy|tk) names="$names $(packages "$job")" ;;
            *) fail 2 "unknown job: $job" ;;
        esac
    done
    names=${names# }
    if [ -e /etc/NIXOS ]; then
        fail 4 "NixOS only changes through configuration.nix. Needed there: ${names:+the equivalent of these Debian packages: }${names:-the rule in $0, in services.udev.packages as 70-v4-lighting.rules (extraRules would come too late)}"
    fi
    case " $* " in *" access "*)
        command -v udevadm >/dev/null || fail 4 "This system has no udev, which gives programs access to devices. Install udev (part of systemd) and try again" ;;
    esac
    [ -n "$names" ] || return 0
    image="Programs can't be installed into this system while it runs."
    if command -v transactional-update >/dev/null; then
        fail 4 "$image In a terminal: sudo transactional-update pkg install $names   Then restart"
    elif [ -e /run/ostree-booted ] && command -v rpm-ostree >/dev/null; then
        fail 4 "$image In a terminal: rpm-ostree install $names   Then restart"
    elif [ -e /run/ostree-booted ]; then
        fail 4 "$image It would need these packages in its image: $names"
    elif [ "$ID" = steamos ]; then
        fail 4 "$image SteamOS removes added packages at every update. To do it anyway, in a terminal: sudo steamos-readonly disable && sudo pacman -S $names"
    fi
    [ -n "$manager" ] || fail 3 "Install the equivalent of these Debian packages: $names"
}

reload_rules() {
    udevadm control --reload || fail 5 "The rule is $1. Restart the computer to finish"
    udevadm trigger --subsystem-match=hidraw --action=change || true  # setup.py checks the result
    udevadm settle --timeout=5 || true
}

allow_access() {
    # uaccess gives access to the person logged in at this computer, not to everyone.
    # Two steps, because the product and the interface are different parents of the device for udev.
    mkdir -p "${RULES%/*}"
    trap 'rm -f "$RULES.new"' EXIT
    models=$(echo "$LIGHTS" | while read -r vendor product interface _; do
        [ -z "$vendor" ] || echo "ATTRS{idVendor}==\"$vendor\", ATTRS{idProduct}==\"$product\", ENV{V4_LIGHTS}=\"$interface\""
    done)
    cat > "$RULES.new" <<RULES
# Installed by V4 Lighting. Remove it with: v4lighting.py --uninstall
SUBSYSTEM!="hidraw", GOTO="v4_end"
$models
ENV{V4_LIGHTS}=="00", ATTRS{bInterfaceNumber}=="00", TAG+="uaccess"
ENV{V4_LIGHTS}=="03", ATTRS{bInterfaceNumber}=="03", TAG+="uaccess"
LABEL="v4_end"
RULES
    mv -f "$RULES.new" "$RULES"
    reload_rules installed
}

# No package is ever removed, and changed settings files are kept.
apt() { apt-get -y --no-remove --no-install-recommends -o DPkg::Lock::Timeout=120 -o Dpkg::Options::=--force-confold "$@"; }

apt_refresh() {
    # The timeout above does not cover the lock on the package lists.
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do
        problem=$(apt update 2>&1) && break
        echo "$problem" >&2
        case $problem in *"get lock"*) sleep 10 ;; *) break ;; esac
    done  # one broken extra repository fails the refresh, but not necessarily the installation
}

install() {
    case $manager in
        apt-get)
            apt install "$@" && return
            apt_refresh
            # A killed installation leaves packages half set up: finish those first.
            [ -z "$(ls /var/lib/dpkg/updates 2>/dev/null)" ] || dpkg --configure -a || true
            apt --fix-broken install "$@" || fail 1 "apt could not install $*" ;;
        dnf) dnf -y --setopt=install_weak_deps=False install "$@" || fail 1 "dnf could not install $*" ;;
        pacman)
            for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do
                [ ! -e /var/lib/pacman/db.lck ] || sleep 10
            done
            # Never "pacman -Sy <name>": new packages on an old system can break it. With no package
            # list at all, one full update that includes the new packages is the only correct way.
            # With an old list the user decides about that update, not this program.
            set -- --noconfirm --needed "$@"
            if ls /var/lib/pacman/sync/*.db >/dev/null 2>&1; then
                pacman -S "$@" || fail 1 "pacman could not install $names"
            else
                pacman -Syu "$@" || fail 1 "pacman could not update the system and install $names"
            fi ;;
        zypper)
            # These four exit codes are remarks about a finished installation, such as "restart needed".
            zypper --non-interactive install --no-recommends "$@" || case $? in
                102|103|106|107) ;;
                *) fail 1 "zypper could not install $*" ;;
            esac ;;
    esac
}

main() {
    only_check=
    [ "${1-}" != --check ] || { only_check=1; shift; }
    [ $# -gt 0 ] || fail 2 "no job given"
    find_manager
    check "$@"
    [ -z "$only_check" ] || exit 0
    [ "$(id -u)" = 0 ] || fail 2 "setup needs administrator rights"
    cd /
    exec </dev/null  # nothing may stop and wait for an answer
    for job; do
        case $job in
            access) allow_access ;;
            remove-access) rm -f "$RULES"; reload_rules removed ;;
            *) names=$(packages "$job"); install $names ;;
        esac
    done
    exit 0
}

main "$@"
