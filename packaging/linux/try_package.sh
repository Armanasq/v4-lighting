#!/bin/sh
# Installs the package for this system from /dist, checks it, installs it over itself, and removes it. For a clean container, as root:
#     docker run --rm -v "$PWD/dist:/dist:ro" -v "$PWD/packaging/linux:/try:ro" fedora:latest sh /try/try_package.sh
# Recommended packages are left out where the system can do that: what the package depends on has to be enough.
set -eu
. /etc/os-release
case "$ID" in
    ubuntu|debian)
        export DEBIAN_FRONTEND=noninteractive
        apt-get update -qq
        install="apt-get install -y -qq --no-install-recommends --reinstall $(echo /dist/*.deb)" remove="apt-get remove -y -qq v4-lighting"
        purge="apt-get purge -y -qq v4-lighting" gone="dpkg -s v4-lighting" ;;  # dpkg remembers a removed package until it is purged
    fedora)
        install="dnf install -y -q --setopt=install_weak_deps=False $(echo /dist/*.rpm)" again="dnf reinstall -y -q $(echo /dist/*.rpm)"
        remove="dnf remove -y -q v4-lighting" gone="rpm -q v4-lighting" ;;
    opensuse*)
        install="zypper -n -q install --no-recommends --allow-unsigned-rpm --force $(echo /dist/*.rpm)" remove="zypper -n -q remove v4-lighting" gone="rpm -q v4-lighting" ;;
    arch)
        pacman -Syu --noconfirm --noprogressbar >/tmp/update 2>&1 || { tail /tmp/update; exit 1; }
        install="pacman -U --noconfirm --noprogressbar $(echo /dist/*.pkg.tar.xz)" remove="pacman -R --noconfirm v4-lighting" gone="pacman -Q v4-lighting" ;;
    *) echo "No package for $ID"; exit 1 ;;
esac
quiet() { "$@" >/tmp/said 2>&1 || { tail -n 40 /tmp/said; exit 1; }; }
echo "== $PRETTY_NAME"
quiet $install
v4-lighting --version
v4-lighting --selftest
# A library that is missing for a part that the self-test doesn't open. GTK is optional.
missing=$(find /usr/lib/v4-lighting /usr/libexec/v4-lighting -type f \( -name '*.so*' -o -perm -100 \) ! -name libqgtk3.so -exec ldd {} + 2>/dev/null | grep 'not found' | sort -u || true)
[ -z "$missing" ] || { echo "$missing"; exit 1; }
quiet ${again:-$install}
v4-lighting --selftest >/dev/null
test -f /usr/lib/udev/rules.d/70-v4-lighting.rules
quiet $remove
for path in /usr/bin/v4-lighting /usr/lib/v4-lighting /usr/libexec/v4-lighting /usr/lib/udev/rules.d/70-v4-lighting.rules \
            /usr/share/polkit-1/actions/v4lighting.package.mouse.policy /usr/share/applications/v4-lighting.desktop; do
    [ ! -e "$path" ] || { echo "$path is still there"; exit 1; }
done
quiet ${purge:-true}
! $gone >/dev/null 2>&1 || { echo "It is still installed"; exit 1; }
echo "PASS  $PRETTY_NAME"
