#!/bin/sh
# The only part of V4 Lighting that runs as root. It accepts the job names below and nothing else.
# With --check first, it only says whether the jobs are possible here. That needs no password.
# Exit codes: 1 failed, 2 wrong use, 3 unknown distribution, 4 not possible on this system,
#             5 worked, but only counts after a restart.
#
# Everything is inside functions and main is called on the last line, so the shell has read the
# whole file before it does anything. Updating the app meanwhile can't change what root runs.
# Only the job "mouse" takes more: it compiles native/mouse_light.c and installs the result for root.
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
MOUSE=/usr/local/libexec/v4-lighting/mouse-light             # setup.py reads it too
MOUSE_RULE=/usr/share/polkit-1/actions/v4lighting.mouse.policy
MOUSE_COUNT=/var/lib/v4-lighting
QMK_RULES=/etc/udev/rules.d/70-v4-qmk.rules
OPENRGB_RULES=/etc/udev/rules.d/70-v4-openrgb.rules
OPENRGB_DEVICES=$(dirname "$0")/openrgb-devices.txt
# The one list of what may be opened: vendor, product, interface, name in the app. setup.py reads it too.
# Only interfaces that carry lighting and nothing else. The others report keys and movement and stay closed.
LIGHTS='
1532 0287 03 keyboard         Razer BlackWidow V4
1532 0287 04 keyboard-map     Razer BlackWidow V4, where its lights are (HID LampArray)
1532 0c02 00 pad              Razer Goliathus Extended Chroma
1038 113a 00 laptop-keyboard  SteelSeries KLC in MSI laptops
1038 1146 00 laptop-bar       SteelSeries ALC in MSI laptops
048d 6004 01 ite-6004         ITE 8291, the keys of Clevo, Tongfang and other laptops
048d 6006 01 ite-6006         ITE 8291
048d 600b 01 ite-600b         ITE 8291
048d ce00 01 ite-ce00         ITE 8291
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
        *" mouse") command -v cc >/dev/null || packages compiler ;;
        "pacman sound") echo libpulse ;;
        *" sound") echo pulseaudio-utils ;;
        "pacman numpy") echo python-numpy ;;
        *" numpy") echo python3-numpy ;;
        "pacman tk") echo python tk ;;
        "dnf tk") echo python3-tkinter ;;
        *" tk") echo python3-tk ;;
        "pacman qt") echo pyside6 ;;
        "apt-get qt")
            # Debian 13, Ubuntu 24.10 and later have PySide6. For the others the app gets its own copy, without
            # root (qt.py), and this only installs the libraries that the copy takes from the system.
            if apt-cache show python3-pyside6.qtwidgets >/dev/null 2>&1; then
                for part in core gui widgets svg svgwidgets opengl openglwidgets network; do echo "python3-pyside6.qt$part"; done
            else
                echo ca-certificates libegl1 libgl1 libx11-xcb1 libdbus-1-3 libfontconfig1 libfreetype6 libglib2.0-0 \
                    libwayland-client0 libwayland-cursor0 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
                    libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-shm0 libxcb-sync1 libxcb-xfixes0 libxcb-xkb1 \
                    libxkbcommon0 libxkbcommon-x11-0
            fi ;;
        *" qt") echo python3-pyside6 ;;
    esac
}

# Refuse before anything is changed. Runs without root too, and on NixOS without any other program.
check() {
    names=
    for job; do
        case $job in
            access|remove-access|remove-mouse) ;;
            mouse) command -v pkexec >/dev/null || fail 4 "This system has no pkexec, which the light of the mouse needs. Install it (polkit) and try again"
                names="$names $(echo $(packages mouse))" ;;
            qmk-access) ;;
            openrgb-access) [ -r "$OPENRGB_DEVICES" ] || fail 4 "$OPENRGB_DEVICES is missing" ;;
            compiler|sound|numpy|tk|qt) names="$names $(echo $(packages "$job"))" ;;
            *) fail 2 "unknown job: $job" ;;
        esac
    done
    names=${names# }
    if [ -e /etc/NIXOS ]; then
        fail 4 "NixOS only changes through configuration.nix. Needed there: ${names:+the equivalent of these Debian packages: }${names:-the rule in $0, in services.udev.packages as 70-v4-lighting.rules (extraRules would come too late)}"
    fi
    case " $* " in *" access "*|*" qmk-access "*|*" openrgb-access "*)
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

# Lights of any maker that follow the HID LampArray standard. The device itself says so at the start of its description,
# and a second application in it, or a key (usage page 7), keeps it closed. setup.py's only() looks for the same.
lamp_rule() {
    cat <<'RULE'
PROGRAM=="/bin/sh -c 'x=$$(od -An -v -tx1 %S%p/device/report_descriptor | tr -cd a-f0-9); case $$x in *a101*a101*|*0507*|*060700*|*[012]b????0700*) exit 1;; 05590901a101*) exit 0;; esac; exit 1'", TAG+="uaccess"
RULE
}

# Keyboards of any maker with QMK firmware, by the start of the description of their "raw HID" (usage FF60:61). It never reports keys by
# itself. But it is also how a keyboard is set up, and most firmware tells there which keys are pressed when it is asked. So this is not
# part of the job "access": the user is told that and decides. A second application in it or keys (page 7, in any form) keep it closed.
qmk_rule() {
    cat <<'RULE'
PROGRAM=="/bin/sh -c 'x=$$(od -An -v -tx1 %S%p/device/report_descriptor | tr -cd a-f0-9); case $$x in *a101*a101*|*0507*|*060700*|*[012]b????0700*) exit 1;; 0660ff0961a101*) exit 0;; esac; exit 1'", TAG+="uaccess"
RULE
}

allow_qmk_access() {
    mkdir -p "${QMK_RULES%/*}"
    trap 'rm -f "$QMK_RULES.new"' EXIT
    cat > "$QMK_RULES.new" <<RULES
# Installed by V4 Lighting for keyboards with QMK firmware. Remove it with: v4lighting.py --uninstall
SUBSYSTEM!="hidraw", GOTO="v4_qmk_end"
$(qmk_rule)
LABEL="v4_qmk_end"
RULES
    mv -f "$QMK_RULES.new" "$QMK_RULES"
    reload_rules installed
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
        [ -z "$vendor" ] || echo "ATTRS{idVendor}==\"$vendor\", ATTRS{idProduct}==\"$product\", ENV{V4_LIGHTS_$interface}=\"1\""
    done)
    tags=$(echo "$LIGHTS" | while read -r _ _ interface _; do
        [ -z "$interface" ] || echo "ENV{V4_LIGHTS_$interface}==\"1\", ATTRS{bInterfaceNumber}==\"$interface\", TAG+=\"uaccess\""
    done | sort -u)
    cat > "$RULES.new" <<RULES
# Installed by V4 Lighting. Remove it with: v4lighting.py --uninstall
SUBSYSTEM!="hidraw", GOTO="v4_end"
$models
$tags
$(lamp_rule)
LABEL="v4_end"
RULES
    mv -f "$RULES.new" "$RULES"
    reload_rules installed
}

# The light of the MSI M99 Pro mouse, 04d9:a31c. Linux gives its light controls no device file, and a rule for the whole mouse
# would let every program of the user send it any command. So root gets a small program that can only read its light and set
# one color and one effect, with a limit (native/mouse_light.c), and polkit lets the person at this computer start just that.
allow_mouse() {
    source=$1/../native
    mkdir -p "${MOUSE%/*}" "${MOUSE_RULE%/*}" "$MOUSE_COUNT"
    trap 'rm -f "$MOUSE.new" "$MOUSE_RULE.new"' EXIT
    cc -std=gnu11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now \
        -o "$MOUSE.new" "$source/mouse_light.c" || fail 1 "the program for the mouse could not be built"
    chmod 755 "$MOUSE.new"
    cat > "$MOUSE_RULE.new" <<POLICY
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<!-- Installed by V4 Lighting. It goes away with the uninstall option of v4lighting.py -->
<policyconfig>
  <action id="v4lighting.mouse">
    <description>Set the light of the MSI M99 Pro mouse</description>
    <message>V4 Lighting wants to set the light of the mouse</message>
    <defaults>
      <allow_any>no</allow_any>
      <allow_inactive>no</allow_inactive>
      <allow_active>yes</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">$MOUSE</annotate>
  </action>
</policyconfig>
POLICY
    mv -f "$MOUSE.new" "$MOUSE"  # the rule comes last: it never allows a program that isn't there
    mv -f "$MOUSE_RULE.new" "$MOUSE_RULE"
    cat "$source/holtek_mouse.h" "$source/mouse_light.c" | sha256sum > "$MOUSE.source"  # setup.py sees from it whether this is the newest
}

# The folder with the count stays: it says how often the mouse was written, and which lighting it had at first.
remove_mouse() {
    rm -f "$MOUSE_RULE" "$MOUSE" "$MOUSE.source"
    rmdir "${MOUSE%/*}" 2>/dev/null || true
}

# The devices that OpenRGB lights. Its own rules open all of a device, also what is typed on it, and the memory bus. These
# open only interfaces with nothing about keys (usage page 7), keyboards or mice (usages 1:6 and 1:2) in their description.
# Page 1 in its long form (060100) is odd enough to stay closed too.
openrgb_rule() {
    cat <<'RULE'
ENV{V4_OPENRGB}=="1", PROGRAM=="/bin/sh -c 'x=$$(od -An -v -tx1 %S%p/device/report_descriptor | tr -cd a-f0-9); case $$x in *0507*|*060700*|*05010906*|*05010902*|*060100*) exit 1;; ?*) exit 0;; esac; exit 1'", TAG+="uaccess"
RULE
}

allow_openrgb_access() {
    mkdir -p "${OPENRGB_RULES%/*}"
    trap 'rm -f "$OPENRGB_RULES.new"' EXIT
    # Only lines of hexadecimal numbers get into the rule, whatever is in the file.
    models=$(grep -E '^[0-9a-f]{4}( [0-9a-f]{4})+$' "$OPENRGB_DEVICES" | while read -r vendor products; do
        echo "ATTRS{idVendor}==\"$vendor\", ATTRS{idProduct}==\"$(echo "$products" | tr ' ' '|')\", ENV{V4_OPENRGB}=\"1\""
    done)
    cat > "$OPENRGB_RULES.new" <<RULES
# Installed by V4 Lighting for OpenRGB. Remove it with: v4lighting.py --uninstall
SUBSYSTEM!="hidraw", GOTO="v4_openrgb_end"
$models
$(openrgb_rule)
LABEL="v4_openrgb_end"
RULES
    mv -f "$OPENRGB_RULES.new" "$OPENRGB_RULES"
    reload_rules installed
}

# No package is ever removed, and changed settings files are kept.
apt() { apt-get -y --no-remove --no-install-recommends -o Acquire::Retries=3 -o DPkg::Lock::Timeout=120 -o Dpkg::Options::=--force-confold "$@"; }

apt_refresh() {
    # The timeout above does not cover the lock on the package lists.
    for _ in 1 2 3 4 5 6 7 8 9 10 11 12; do
        # Shown even if it worked: without a network it only warns, and that explains the failure after it.
        if problem=$(apt update 2>&1); then echo "$problem" >&2; break; fi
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
            # Tried twice, because it gives up on a slow server but keeps what it has downloaded.
            # Without --needed, because an interrupted installation counts as installed for pacman.
            set -- --noconfirm "$@"
            if ls /var/lib/pacman/sync/*.db >/dev/null 2>&1; then
                pacman -S "$@" || pacman -S "$@" || fail 1 "pacman could not install $names"
            else
                pacman -Syu "$@" || pacman -Syu "$@" || fail 1 "pacman could not update the system and install $names"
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
    [ -z "$only_check" ] || { echo "$names"; exit 0; }
    [ "$(id -u)" = 0 ] || fail 2 "setup needs administrator rights"
    here=$(cd "$(dirname "$0")" && pwd)
    cd /
    exec </dev/null  # nothing may stop and wait for an answer
    for job; do
        case $job in
            access) allow_access ;;
            mouse)
                names=$(packages mouse); [ -z "$names" ] || install $names
                allow_mouse "$here" ;;
            remove-mouse) remove_mouse ;;
            qmk-access) allow_qmk_access ;;
            openrgb-access) allow_openrgb_access ;;
            remove-access) rm -f "$RULES" "$QMK_RULES" "$OPENRGB_RULES"; reload_rules removed ;;
            qt)
                [ "$manager" != apt-get ] || apt_refresh  # only a fresh list says whether it has PySide6
                names=$(echo $(packages qt)); install $names ;;
            *) names=$(packages "$job"); install $names ;;
        esac
    done
    exit 0
}

main "$@"
