#!/bin/sh
# Lets the app set the light of an MSI M99 Pro mouse (04d9:a31c). Nothing in the app calls this: only a person does, after
# reading what it allows. In a terminal:
#
#     sudo sh v4/system/setup-mouse.sh install
#     sudo sh v4/system/setup-mouse.sh remove
#
# It installs two files: a small program that can read the light and set one color and one effect, at most 20 times an hour
# and 50 times a day (v4/native/mouse_light.c), and a rule that lets the person sitting at this computer start just this
# program as root without a password. The mouse itself stays closed to every other program.
#
# DESTDIR=/some/folder installs into that folder instead, for the check. The whole script is read before main starts.
set -eu
PATH=/usr/sbin:/usr/bin:/sbin:/bin
umask 022
PROGRAM=/usr/local/libexec/v4-lighting/mouse-light
POLICY=/usr/share/polkit-1/actions/v4lighting.mouse.policy
COUNT=/var/lib/v4-lighting
root=${DESTDIR:-}

install_files() {
    source=$(cd "$(dirname "$1")/../native" && pwd)
    command -v cc >/dev/null || { echo "V4: a C compiler is needed, such as the package gcc" >&2; exit 1; }
    command -v pkexec >/dev/null || { echo "V4: pkexec is needed, from the package policykit-1 or polkit" >&2; exit 1; }
    mkdir -p "$root${PROGRAM%/*}" "$root${POLICY%/*}" "$root$COUNT"
    trap 'rm -f "$root$PROGRAM.new" "$root$POLICY.new"' EXIT
    cc -std=gnu11 -O2 -Wall -Wextra -Werror -D_FORTIFY_SOURCE=2 -fstack-protector-strong -fPIE -pie -Wl,-z,relro,-z,now \
        -o "$root$PROGRAM.new" "$source/mouse_light.c"
    chmod 755 "$root$PROGRAM.new"
    cat > "$root$POLICY.new" <<XML
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<!-- Installed by V4 Lighting. Remove it with: sudo sh v4/system/setup-mouse.sh remove -->
<policyconfig>
  <action id="v4lighting.mouse">
    <description>Set the light of the MSI M99 Pro mouse</description>
    <message>V4 Lighting wants to set the light of the mouse</message>
    <defaults>
      <allow_any>no</allow_any>
      <allow_inactive>no</allow_inactive>
      <allow_active>yes</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">$PROGRAM</annotate>
  </action>
</policyconfig>
XML
    mv -f "$root$PROGRAM.new" "$root$PROGRAM"  # the rule comes last: it never allows a program that isn't there
    mv -f "$root$POLICY.new" "$root$POLICY"
    echo "Installed $PROGRAM and the rule for it. The mouse was not touched."
}

# The count stays: it is the memory of how often the mouse was written, and of the lighting that it had at first.
remove_files() {
    rm -f "$root$POLICY" "$root$PROGRAM"
    rmdir "$root${PROGRAM%/*}" 2>/dev/null || true
    echo "Removed. $COUNT/mouse stays, if there is one: it holds the lighting that the mouse had at first."
}

main() {
    [ -n "$root" ] || [ "$(id -u)" = 0 ] || { echo "V4: this needs administrator rights: sudo sh $1 ${2-install}" >&2; exit 2; }
    case ${2-} in
        install) install_files "$1" ;;
        remove) remove_files ;;
        *) echo "use: sudo sh $1 install, or: sudo sh $1 remove" >&2; exit 2 ;;
    esac
    exit 0
}

main "$0" "$@"
