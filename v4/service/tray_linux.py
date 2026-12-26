"""The icon on Linux: a StatusNotifierItem over D-Bus, with its menu as com.canonical.dbusmenu. KDE shows these, as does GNOME with the
AppIndicator extension, which Ubuntu has switched on. Without such a tray nothing is shown, and the icon appears if one starts later.

GLib talks to D-Bus, called directly as in devices/network/bluetooth.py: nothing has to be installed. What D-Bus is told and asks is in
Item, which needs no bus; values are written as GVariant text.
"""
import ctypes
import logging
import os
import threading

from ..devices.network import bluetooth
from .tray import ASSETS, NAME

ITEM, MENU = "org.kde.StatusNotifierItem", "com.canonical.dbusmenu"
ITEM_PATH, MENU_PATH = "/StatusNotifierItem", "/MenuBar"
WATCHER, WATCHER_PATH = "org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher"
BUS, BUS_PATH = "org.freedesktop.DBus", "/org/freedesktop/DBus"
INTERFACES = """<node>
<interface name="org.kde.StatusNotifierItem">
 <property name="Category" type="s" access="read"/><property name="Id" type="s" access="read"/>
 <property name="Title" type="s" access="read"/><property name="Status" type="s" access="read"/>
 <property name="WindowId" type="i" access="read"/><property name="IconName" type="s" access="read"/>
 <property name="IconThemePath" type="s" access="read"/><property name="IconPixmap" type="a(iiay)" access="read"/>
 <property name="OverlayIconName" type="s" access="read"/><property name="AttentionIconName" type="s" access="read"/>
 <property name="ToolTip" type="(sa(iiay)ss)" access="read"/><property name="ItemIsMenu" type="b" access="read"/>
 <property name="Menu" type="o" access="read"/>
 <method name="ContextMenu"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
 <method name="Activate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
 <method name="SecondaryActivate"><arg type="i" direction="in"/><arg type="i" direction="in"/></method>
 <method name="Scroll"><arg type="i" direction="in"/><arg type="s" direction="in"/></method>
 <signal name="NewToolTip"/><signal name="NewStatus"><arg type="s"/></signal>
</interface>
<interface name="com.canonical.dbusmenu">
 <property name="Version" type="u" access="read"/><property name="TextDirection" type="s" access="read"/>
 <property name="Status" type="s" access="read"/><property name="IconThemePath" type="as" access="read"/>
 <method name="GetLayout"><arg type="i" direction="in"/><arg type="i" direction="in"/><arg type="as" direction="in"/>
  <arg type="u" direction="out"/><arg type="(ia{sv}av)" direction="out"/></method>
 <method name="GetGroupProperties"><arg type="ai" direction="in"/><arg type="as" direction="in"/><arg type="a(ia{sv})" direction="out"/></method>
 <method name="GetProperty"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="out"/></method>
 <method name="Event"><arg type="i" direction="in"/><arg type="s" direction="in"/><arg type="v" direction="in"/><arg type="u" direction="in"/></method>
 <method name="EventGroup"><arg type="a(isvu)" direction="in"/><arg type="ai" direction="out"/></method>
 <method name="AboutToShow"><arg type="i" direction="in"/><arg type="b" direction="out"/></method>
 <method name="AboutToShowGroup"><arg type="ai" direction="in"/><arg type="ai" direction="out"/><arg type="ai" direction="out"/></method>
 <signal name="LayoutUpdated"><arg type="u"/><arg type="i"/></signal>
</interface>
</node>"""


def quoted(text):
    """A string as GVariant text."""
    return "'" + "".join("\\" + c if c in "\\'" else c if c.isprintable() else f"\\U{ord(c):08x}" for c in text) + "'"


def table(properties):
    """{name: GVariant text} as a{sv}."""
    return "{%s}" % ", ".join(f"{quoted(name)}: <{value}>" for name, value in properties.items()) if properties else "@a{sv} {}"


def array(kind, values):
    return f"[{', '.join(values)}]" if values else f"@a{kind} []"


class Item:
    """What the bus is told about the icon and its menu, and what it asks of them."""
    def __init__(self, tray):
        self.tray, self.numbers, self.revision = tray, {}, 1
        self.lines, self.children, self.commands = {}, {}, {}  # by the number of the line in the menu, 0 for all of it
        self.build()

    def build(self):
        """Take the menu of the tray as it is now. Returns whether it is another one. A line keeps its number, so that a click on a menu
        that was opened before a change still means the same."""
        lines, children, commands = {0: {"children-display": "'submenu'"}}, {}, {}

        def add(items, parent, where):
            for place, item in enumerate(items):
                number = self.numbers.setdefault(item.command or item.label or f"line {where} {place}", len(self.numbers) + 1)
                children.setdefault(parent, []).append(number)
                if item.command:
                    commands[number] = item.command
                said = {"label": quoted(item.label.replace("_", "__"))} if item.label else {"type": "'separator'"}  # one _ would underline
                if item.checked is not None:
                    said.update({"toggle-type": "'radio'", "toggle-state": str(int(item.checked))})
                if item.items:
                    said["children-display"] = "'submenu'"
                    add(item.items, number, item.label)
                lines[number] = said

        add(self.tray.menu(), 0, "")
        changed = bool(self.lines) and (lines, children) != (self.lines, self.children)
        self.lines, self.children, self.commands = lines, children, commands
        self.revision += changed
        return changed

    def property(self, interface, name):
        """The GVariant text of a property, or None."""
        if interface == MENU:
            return {"Version": "uint32 3", "TextDirection": "'ltr'", "Status": "'normal'", "IconThemePath": "@as []"}.get(name)
        return {"Category": "'Hardware'", "Id": "'v4-lighting'", "Title": quoted(NAME), "Status": "'Active'" if self.tray.visible else "'Passive'",
                "WindowId": "0", "IconName": quoted(str(ASSETS / "icon.png")), "IconThemePath": "''", "IconPixmap": "@a(iiay) []",
                "OverlayIconName": "''", "AttentionIconName": "''", "ToolTip": f"('', @a(iiay) [], {quoted(self.tray.tooltip())}, '')",
                "ItemIsMenu": "false", "Menu": f"objectpath '{MENU_PATH}'"}.get(name)

    def layout(self, number, depth):
        inner = self.children.get(number, []) if depth else []
        return f"({number}, {table(self.lines[number])}, {array('v', [f'<{self.layout(child, depth - 1)}>' for child in inner])})"

    def answer(self, method, arguments):
        """(the GVariant text of the reply, the commands to carry out) for a method of either interface."""
        commands = []
        if method == "Activate":
            commands = ["open"]
        elif method == "GetLayout":
            number = arguments[0] if arguments[0] in self.lines else 0
            return f"(uint32 {self.revision}, {self.layout(number, arguments[1])})", commands
        elif method == "GetGroupProperties":
            wanted, names = arguments
            found = [f"({number}, {table({k: v for k, v in self.lines[number].items() if not names or k in names})})"
                     for number in (wanted or self.lines) if number in self.lines]
            return f"({array('(ia{sv})', found)},)", commands
        elif method == "GetProperty":
            return f"(<{self.lines.get(arguments[0], {}).get(arguments[1], quoted(''))}>,)", commands
        elif method in ("Event", "EventGroup"):
            events = [arguments] if method == "Event" else arguments[0]
            commands = [self.commands[number] for number, what, *_ in events if what == "clicked" and number in self.commands]
            return "()" if method == "Event" else "(@ai [],)", commands
        elif method == "AboutToShow":
            return "(false,)", commands
        elif method == "AboutToShowGroup":
            return "(@ai [], @ai [])", commands
        return "()", commands


METHOD = ctypes.CFUNCTYPE(None, *[ctypes.c_void_p, *[ctypes.c_char_p] * 4, *[ctypes.c_void_p] * 3])
GET = ctypes.CFUNCTYPE(ctypes.c_void_p, *[ctypes.c_void_p, *[ctypes.c_char_p] * 4, *[ctypes.c_void_p] * 2])
SIGNAL = ctypes.CFUNCTYPE(None, *[ctypes.c_void_p, *[ctypes.c_char_p] * 4, *[ctypes.c_void_p] * 2])


class VTable(ctypes.Structure):
    """GDBusInterfaceVTable"""
    _fields_ = [("method_call", METHOD), ("get_property", GET), ("set_property", ctypes.c_void_p), ("padding", ctypes.c_void_p * 8)]


def _glib():
    """GLib with its own declarations: those of other modules take other kinds of callbacks."""
    bluetooth._load()  # raises OSError where there is no GLib; its _value() reads what D-Bus says
    lib = ctypes.CDLL("libgio-2.0.so.0")
    p, s, i, u = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_uint
    for name, result, arguments in (
            ("g_bus_get_sync", p, [i, p, p]), ("g_dbus_connection_set_exit_on_close", None, [p, i]), ("g_dbus_connection_flush_sync", i, [p, p, p]),
            ("g_main_context_new", p, []), ("g_main_context_push_thread_default", None, [p]), ("g_main_context_iteration", i, [p, i]),
            ("g_main_context_wakeup", None, [p]), ("g_variant_parse", p, [p, s, p, p, p]), ("g_variant_ref", p, [p]), ("g_variant_unref", None, [p]),
            ("g_dbus_node_info_new_for_xml", p, [s, p]), ("g_dbus_node_info_lookup_interface", p, [p, s]),
            ("g_dbus_connection_register_object", u, [p, s, p, ctypes.POINTER(VTable), p, p, p]),
            ("g_dbus_method_invocation_return_value", None, [p, p]), ("g_dbus_connection_emit_signal", i, [p, s, s, s, s, p, p]),
            ("g_dbus_connection_call", None, [p, s, s, s, s, p, p, i, i, p, p, p]),
            ("g_dbus_connection_signal_subscribe", u, [p, s, s, s, s, s, u, SIGNAL, p, p])):
        function = getattr(lib, name)
        function.restype, function.argtypes = result, arguments
    return lib


class Icon:
    def __init__(self, tray):
        folder = os.environ.get("XDG_RUNTIME_DIR")
        if not os.environ.get("DBUS_SESSION_BUS_ADDRESS") and not (folder and os.path.exists(os.path.join(folder, "bus"))):
            raise OSError("there is no session bus")  # GLib would start one of its own
        self.tray, self.lib, self.item = tray, _glib(), Item(tray)
        self.bus = self.context = self.error = None
        self.name, self.count, self.pending, self.closing = "", 0, True, False
        ready = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(ready,), name="tray", daemon=True)
        self.thread.start()
        if not ready.wait(5) or not self.bus:
            raise OSError(self.error or "the session bus does not answer")

    def update(self):
        """What the tray shows, or whether it shows, has changed."""
        self.pending = True
        self.lib.g_main_context_wakeup(self.context)

    def close(self):
        self.closing = True
        self.lib.g_main_context_wakeup(self.context)
        self.thread.join(3)

    # From here on the thread of the icon, on which GLib calls back

    def _parse(self, text):
        return self.lib.g_variant_parse(None, text.encode("utf-8", "replace"), None, None, None)

    def _call(self, to, path, interface, method, text):
        """Ask without waiting: a tray may ask us about the item before it answers. Without a tray the answer is an error that nobody needs."""
        values = self._parse(text)
        self.lib.g_dbus_connection_call(self.bus, to.encode(), path.encode(), interface.encode(), method.encode(), values, None, 0, -1, None, None, None)
        self.lib.g_variant_unref(values)

    def _signal(self, path, interface, name, text=None):
        values = self._parse(text) if text else None
        self.lib.g_dbus_connection_emit_signal(self.bus, None, path.encode(), interface.encode(), name.encode(), values, None)
        if values:
            self.lib.g_variant_unref(values)

    def _register(self):
        self._call(WATCHER, WATCHER_PATH, WATCHER, "RegisterStatusNotifierItem", f"({quoted(self.name)},)")

    def _apply(self):
        """Be there or not, as the tray says, and tell what changed. Hidden means without a name, which takes it out of every tray."""
        changed = self.item.build()
        if self.tray.visible and not self.name:
            self.count += 1
            self.name = f"{ITEM}-{os.getpid()}-{self.count}"
            self._call(BUS, BUS_PATH, BUS, "RequestName", f"({quoted(self.name)}, uint32 0)")
            self._register()
        elif not self.tray.visible and self.name:
            self._call(BUS, BUS_PATH, BUS, "ReleaseName", f"({quoted(self.name)},)")
            self.name = ""
        if changed:
            self._signal(MENU_PATH, MENU, "LayoutUpdated", f"(uint32 {self.item.revision}, 0)")
        self._signal(ITEM_PATH, ITEM, "NewToolTip")
        self._signal(ITEM_PATH, ITEM, "NewStatus", "('Active',)" if self.tray.visible else "('Passive',)")

    def _method(self, _, __, ___, ____, method, values, invocation, _____):
        commands, reply = [], "()"
        try:
            arguments = bluetooth._value(self.lib.g_variant_ref(values))  # it frees what it reads
            reply, commands = self.item.answer(method.decode(), arguments)
        except Exception:
            logging.exception("The icon in the notification area could not answer")
        answer = self._parse(reply)
        self.lib.g_dbus_method_invocation_return_value(invocation, answer)
        if answer:
            self.lib.g_variant_unref(answer)
        for command in commands:
            try:
                self.tray.select(command)
            except Exception:
                logging.exception("The menu of the icon could not do that")

    def _get(self, _, __, ___, interface, name, ____, _____):
        try:
            text = self.item.property(interface.decode(), name.decode())
            return self._parse(text) if text is not None else None
        except Exception:
            logging.exception("The icon in the notification area could not answer")
            return None

    def _owner(self, _, __, ___, ____, _____, values, ______):
        """A tray has started, or started again."""
        said = bluetooth._value(self.lib.g_variant_ref(values))
        if said[2] and self.name:
            self._register()

    def _run(self, ready):
        lib = self.lib
        try:
            self.context = lib.g_main_context_new()
            lib.g_main_context_push_thread_default(self.context)  # what is registered from here on is called here
            bus = lib.g_bus_get_sync(2, None, None)  # G_BUS_TYPE_SESSION
            node = lib.g_dbus_node_info_new_for_xml(INTERFACES.encode(), None)
            if not bus or not node:
                return
            lib.g_dbus_connection_set_exit_on_close(bus, 0)  # else the service would end with the bus
            method, get, owner = METHOD(self._method), GET(self._get), SIGNAL(self._owner)  # alive as long as this thread
            table_ = VTable(method_call=method, get_property=get)
            for path, interface in (ITEM_PATH, ITEM), (MENU_PATH, MENU):
                if not lib.g_dbus_connection_register_object(bus, path.encode(), lib.g_dbus_node_info_lookup_interface(node, interface.encode()),
                                                             ctypes.byref(table_), None, None, None):
                    self.error = f"{interface} could not be offered"
                    return
            lib.g_dbus_connection_signal_subscribe(bus, BUS.encode(), BUS.encode(), b"NameOwnerChanged", BUS_PATH.encode(), WATCHER.encode(), 0,
                                                   owner, None, None)
            self.bus = bus
        finally:
            ready.set()
        while not self.closing:
            if self.pending:
                self.pending = False
                self._apply()
            lib.g_main_context_iteration(self.context, 1)
        if self.name:
            self._call(BUS, BUS_PATH, BUS, "ReleaseName", f"({quoted(self.name)},)")
            lib.g_dbus_connection_flush_sync(self.bus, None, None)
