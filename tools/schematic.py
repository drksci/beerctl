#!/usr/bin/env python3
"""Build the KiCad schematic of the finished plug from hardware/netlist.csv.

Writes hardware/beerctl-plug/beerctl-plug.kicad_sch (and a minimal .kicad_pro).
Also draws docs/img/schematic.svg, a picture of the sheet in the guide's figure
style. Needs nothing but Python. If kicad-cli is on the PATH it also exports
KiCad's own netlist from the sheet and checks it against the CSV.

    python3 tools/schematic.py
"""
import csv
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HW = ROOT / "hardware"
NAME = "beerctl-plug"
OUT = HW / NAME
NS = uuid.UUID("6f1d3c52-8a0e-4b7e-9c0a-be3c71000000")

# Symbol library ids as they are in the stock KiCad libraries; the copies used here are in hardware/symbols/.
LIBS = {
    "Arduino_Nano_v3.x": "MCU_Module",
    "Conn_02x14_Counter_Clockwise": "Connector_Generic",
    "+5V": "power", "GND": "power", "PWR_FLAG": "power",
}
STUB = 5.08
JX, JY = 96.52, 86.36      # socket plug J1
AX, AY = 193.04, 86.36     # Nano A1


def uid(*key):
    """Stable UUIDs, so regenerating the file gives a clean diff."""
    return str(uuid.uuid5(NS, "/".join(str(k) for k in key)))


def mm(v):
    return f"{round(v, 4):g}"


def balanced(text, start):
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError("unbalanced")


def load_symbols():
    """name -> (s-expression renamed for lib_symbols, {pin number: (name, x, y, angle)})."""
    text = (HW / "symbols" / "beerctl.kicad_sym").read_text()
    out = {}
    for name, lib in LIBS.items():
        s = balanced(text, text.index(f'(symbol "{name}"'))
        pins = {}
        for m in re.finditer(r'\(pin \w+ \w+ \(at ([-\d.]+) ([-\d.]+) (\d+)\) \(length [\d.]+\)(?: hide)?\s*'
                             r'\(name "([^"]*)"[^\n]*\n\s*\(number "([^"]*)"', s):
            x, y, a, pname, num = m.groups()
            pins[num] = (pname, float(x), float(y), int(a))
        out[name] = (s.replace(f'(symbol "{name}"', f'(symbol "{lib}:{name}"', 1), pins)
    return out


def read_netlist():
    with open(HW / "netlist.csv") as f:
        return list(csv.DictReader(f))


def build():
    syms = load_symbols()
    rows = read_netlist()
    root = uid("root")
    items = []
    counters = {}

    def place(sym, ref, value, x, y, footprint="", ref_at=None, val_at=None, hide_ref=False, rot=0, val_just=""):
        lib = LIBS[sym]
        _, pins = syms[sym]
        rx, ry = ref_at or (x, y - 3.81)
        vx, vy = val_at or (x, y + 3.81)
        hide = " hide" if hide_ref else ""
        vj = f" (justify {val_just})" if val_just else ""
        o = [f'  (symbol (lib_id "{lib}:{sym}") (at {mm(x)} {mm(y)} {rot}) (unit 1)',
             f'    (in_bom yes) (on_board yes) (dnp no)',
             f'    (uuid {uid("sym", ref)})',
             f'    (property "Reference" "{ref}" (at {mm(rx)} {mm(ry)} {rot})\n      (effects (font (size 1.27 1.27)){hide})\n    )',
             f'    (property "Value" "{value}" (at {mm(vx)} {mm(vy)} {rot})\n      (effects (font (size 1.27 1.27)){vj})\n    )',
             f'    (property "Footprint" "{footprint}" (at {mm(x)} {mm(y)} 0)\n      (effects (font (size 1.27 1.27)) hide)\n    )',
             f'    (property "Datasheet" "" (at {mm(x)} {mm(y)} 0)\n      (effects (font (size 1.27 1.27)) hide)\n    )']
        for num in sorted(pins, key=lambda n: int(n)):
            o.append(f'    (pin "{num}" (uuid {uid("pin", ref, num)}))')
        o.append(f'    (instances\n      (project "{NAME}"\n        (path "/{root}"\n          (reference "{ref}") (unit 1)\n        )\n      )\n    )')
        o.append("  )")
        items.append("\n".join(o))

    def power(sym, x, y, side=""):
        """A power symbol. side "left"/"right" lays it on its side at the end of a horizontal lead."""
        counters[sym] = counters.get(sym, 0) + 1
        ref = f'#{"FLG" if sym == "PWR_FLAG" else "PWR"}0{counters[sym]}{ {"+5V": "A", "GND": "B", "PWR_FLAG": "C"}[sym] }'
        if side:
            d = -1 if side == "left" else 1
            place(sym, ref, sym, x, y, ref_at=(x, y + 5.08), val_at=(x + d * 4.445, y), hide_ref=True,
                  rot=90, val_just="left" if side == "left" else "right")
        else:
            up = sym != "GND"
            place(sym, ref, sym, x, y, ref_at=(x, y + (-3.81 if up else 6.35)),
                  val_at=(x, y + (-5.08 if sym == "PWR_FLAG" else -3.556 if up else 3.81)), hide_ref=True)

    def junction(x, y):
        items.append(f'  (junction (at {mm(x)} {mm(y)}) (diameter 0) (color 0 0 0 0)\n    (uuid {uid("junction", mm(x), mm(y))})\n  )')

    def wire(x1, y1, x2, y2):
        items.append(f'  (wire (pts (xy {mm(x1)} {mm(y1)}) (xy {mm(x2)} {mm(y2)}))\n    (stroke (width 0) (type default))\n'
                     f'    (uuid {uid("wire", mm(x1), mm(y1), mm(x2), mm(y2))})\n  )')

    def label(text, x, y, left):
        a, j = (180, "right") if left else (0, "left")
        items.append(f'  (label "{text}" (at {mm(x)} {mm(y)} {a}) (fields_autoplaced)\n'
                     f'    (effects (font (size 1.27 1.27)) (justify {j} bottom))\n    (uuid {uid("label", text, mm(x), mm(y))})\n  )')

    def nc(x, y):
        items.append(f'  (no_connect (at {mm(x)} {mm(y)}) (uuid {uid("nc", mm(x), mm(y))}))')

    def note(text, x, y, justify="left", size=1.27, bold=False):
        text = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        b = " bold" if bold else ""
        items.append(f'  (text "{text}" (at {mm(x)} {mm(y)} 0)\n'
                     f'    (effects (font (size {size} {size}){b}) (justify {justify} bottom))\n    (uuid {uid("text", mm(x), mm(y))})\n  )')

    def end(pins, num, ox, oy):
        _, px, py, a = pins[num]
        return ox + px, oy - py, a            # symbol y is up, sheet y is down

    jp, ap = syms["Conn_02x14_Counter_Clockwise"][1], syms["Arduino_Nano_v3.x"][1]
    nano_num = {}
    for num, (pname, *_rest) in ap.items():
        nano_num.setdefault(pname.split("/")[0].replace("+5V", "5V"), []).append(num)

    place("Conn_02x14_Counter_Clockwise", "J1", "U1 socket plug (DIP-28, 0.3 in)", JX, JY,
          "Package_DIP:DIP-28_W7.62mm_Socket", ref_at=(JX + 1.27, JY - 20.32), val_at=(JX + 1.27, JY + 22.86))
    place("Arduino_Nano_v3.x", "A1", "Arduino Nano (USB-C clone)", AX, AY,
          "Module:Arduino_Nano", ref_at=(AX - 7.62, AY - 24.13), val_at=(AX, AY + 39.37))

    nets, used_nano = {}, set()
    for r in rows:
        n, nano = r["socket_pin"], r["plug_nano_pin"]
        x, y, a = end(jp, n, JX, JY)
        left = a == 0                          # pin drawn pointing right sits on the symbol's left edge
        d = -1 if left else 1
        desc = f'{r["traced_function"]} ({r["confidence"]})'
        if not nano:
            nc(x, y)
            note(desc, x + d * 3.81, y + 0.635, "right" if left else "left")
            continue
        wire(x, y, x + d * STUB, y)
        if nano in ("5V", "GND"):
            net = "+5V" if nano == "5V" else "GND"
            power(net, x + d * STUB, y, side="left" if left else "right")
            note(desc, x + d * (STUB + 12.7), y + 0.635, "right" if left else "left")
            targets = nano_num[nano]
            if net == "+5V":
                tx, ty, _ = end(ap, targets[0], AX, AY)
                wire(tx, ty, tx, ty - 2.54)
                power(net, tx, ty - 2.54)
            else:                              # both GND pins on the Nano are tied; the flag tells ERC the net is driven
                xs = sorted(end(ap, t, AX, AY)[0] for t in targets)
                gy = end(ap, targets[0], AX, AY)[1] + 5.08
                for gx in xs:
                    wire(gx, gy - 5.08, gx, gy)
                wire(xs[0], gy, xs[1], gy)
                wire(xs[1], gy, xs[1] + 7.62, gy)
                junction(xs[1], gy)
                power(net, xs[0], gy)
                power("PWR_FLAG", xs[1] + 7.62, gy)
        else:
            net = f"S{int(n):02d}_{nano}"
            label(net, x + d * STUB, y, left)
            note(desc, x + d * (STUB + 12.7), y + 0.635, "right" if left else "left")
            targets = nano_num[nano]
            tx, ty, ta = end(ap, targets[0], AX, AY)
            tl = ta == 0
            td = -1 if tl else 1
            wire(tx, ty, tx + td * STUB, ty)
            label(net, tx + td * STUB, ty, tl)
        nets.setdefault(net, set()).add(f"J1.{n}")
        for t in targets:
            nets[net].add(f"A1.{t}")
            used_nano.add(t)
    for num in ap:
        if num not in used_nano:
            x, y, _ = end(ap, num, AX, AY)
            nc(x, y)

    note("beerctl: finished plug", 25.4, 25.4, size=2.54, bold=True)
    note("Arduino Nano in place of U1 (ABOV MC80F0708) on main board GB-DG3-1058-MAIN-V1.0.\n"
         "Generated from hardware/netlist.csv by tools/schematic.py. Edit the CSV, not this sheet.", 25.4, 33.02)
    note("PROVISIONAL. This is the bank 1 pin map from the rig. Do not order a board from it\n"
         "until the sniff stage of the build guide has confirmed every pin.", 25.4, 41.91, bold=True)
    note("Net names are S<socket pin>_<Nano pin>. J1 is numbered as a DIP, pin 1 at the notch.\n"
         "Socket pins 21 to 23 (oscillator, reset) and 25 to 28 (bank 2 on the rig) get no lead.\n"
         "The fridge's 5 V rail powers the Nano through its 5V pin. A6 and A7 are analogue inputs only.",
         25.4, 139.7)

    lib_symbols = "\n".join("    " + syms[s][0].replace("\n", "\n  ") for s in LIBS)
    sch = "\n".join([
        f'(kicad_sch (version 20230121) (generator eeschema)\n',
        f'  (uuid {root})\n',
        '  (paper "A4")\n',
        '  (title_block\n    (title "beerctl finished plug: Arduino Nano to U1 socket")\n    (rev "provisional (bank 1 map)")\n'
        '    (comment 1 "Generated from hardware/netlist.csv by tools/schematic.py")\n'
        '    (comment 2 "Do not order a board until the sniff stage confirms the pin map")\n  )\n',
        f'  (lib_symbols\n{lib_symbols}\n  )\n',
        "\n".join(items),
        '\n  (sheet_instances\n    (path "/" (page "1"))\n  )\n)\n',
    ])
    OUT.mkdir(exist_ok=True)
    (OUT / f"{NAME}.kicad_sch").write_text(sch)
    pro = OUT / f"{NAME}.kicad_pro"
    if not pro.exists():
        pro.write_text('{\n  "meta": {\n    "filename": "%s.kicad_pro",\n    "version": 1\n  }\n}\n' % NAME)
    return nets, rows, {num: v[0] for num, v in ap.items()}


# ---------------------------------------------------------------- picture of the sheet, in the guide's figure style
# Same tokens as tools/guide.py: warm paper, near-black ink, Inter text, JetBrains Mono for data, flat corners,
# and the guide's own wire colours per function group.
INK, MUTE, FAINT, LINE, SUNKEN, CARD = "#0c0c0b", "#46443f", "#595854", "#cbc7be", "#f1f0ec", "#ffffff"
MONO = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
GROUPS = [  # (keyword in traced_function, colour, legend name); first match wins
    ("load", "#c2338b", "loads"), ("buzzer", "#8a3ffc", "buzzer"), ("segment", "#d9730d", "display segments"),
    ("temperature", "#0e8a8a", "temperature sensor"), ("display digit", "#1f6feb", "display digits / key line"),
    ("5 V", "#b8860b", "5 V"), ("ground", "#141413", "ground"),
]
NANO_LEFT = ["1", "2", "5", "6", "7", "8", "9", "10", "11", "12", "13", "14", "15", "16"]
NANO_RIGHT = ["30", "27", "17", "28", "3", "18", "19", "20", "21", "22", "23", "24", "25", "26", "29", "4"]


def group(func):
    return next(((c, name) for key, c, name in GROUPS if key in func), (FAINT, "no lead"))


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def figure(nets, rows, nano_names):
    net_of = {node: net for net, nodes in nets.items() for node in nodes}
    colour = {}
    for r in rows:
        net = net_of.get(f'J1.{r["socket_pin"]}')
        if net:
            colour[net] = group(r["traced_function"])[0]
    RH, TW, STUB_PX = 26, 86, 26
    W, top = 1280, 126
    jx, jw, ax, aw = 392, 112, 1006, 132
    jtop = top + RH                      # J1 has 14 rows, A1 has 16: centre J1 on A1
    H = top + 16 * RH + 118
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Schematic of the finished plug" '
         f'font-family="Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif">',
         f'<rect width="{W}" height="{H}" fill="{SUNKEN}"/>']
    T = lambda x, y, t, size=13, fill=INK, anchor="start", weight=400, mono=False, extra="": (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"'
        + (f' font-family="{MONO}"' if mono else "") + f'{extra}>{t}</text>')
    # header
    o.append(T(28, 38, "SCHEMATIC", 10.5, MUTE, weight=500, mono=True, extra=' letter-spacing="1.6"'))
    o.append(T(28, 68, "Finished plug", 26, INK, weight=800, extra=' letter-spacing="-0.8"'))
    o.append(T(214, 68, "Arduino Nano in place of U1", 14, MUTE))
    o.append(f'<rect x="{W - 28 - 292}" y="42" width="292" height="30" fill="none" stroke="#c27a00" stroke-width="1.5"/>')
    o.append(T(W - 28 - 146, 61.5, "PROVISIONAL · BANK 1 PIN MAP", 10.5, "#c27a00", "middle", 600, True, ' letter-spacing="1.2"'))
    o.append(f'<line x1="28" y1="88" x2="{W - 28}" y2="88" stroke="{LINE}"/>')

    def tag(x, y, text, col, left, power=False):
        x0 = x - TW if left else x
        fill, tcol = (col, "#ffffff") if power else (CARD, col)
        return (f'<rect x="{x0}" y="{y - 10}" width="{TW}" height="20" fill="{fill}" stroke="{col}" stroke-width="1.5"/>'
                + T(x0 + TW / 2, y + 4, esc(text), 11, tcol, "middle", 600, True))

    def pin(x, y, left, num, net, inner, inner_w=600):
        """One pin on a part edge at x: stub outwards, pad number over the stub, name inside the body."""
        d = -1 if left else 1
        col = colour.get(net, LINE) if net else LINE
        o.append(f'<line x1="{x}" y1="{y}" x2="{x + d * STUB_PX}" y2="{y}" stroke="{col}" stroke-width="{2.5 if net else 1.5}"/>')
        o.append(T(x - d * 10, y + 4.5, esc(inner), 12, INK, "start" if left else "end", inner_w, True))
        if num:
            o.append(T(x + d * 13, y - 5, num, 8.5, FAINT, "middle", 500, True))
        ex = x + d * STUB_PX
        if net:
            o.append(tag(ex, y, net, col, left, power=net in ("+5V", "GND")))
        else:
            o.append(f'<path d="M{ex - 4},{y - 4} L{ex + 4},{y + 4} M{ex - 4},{y + 4} L{ex + 4},{y - 4}" stroke="{FAINT}" stroke-width="1.5"/>')
        return ex + d * (TW if net else 4)

    def part(x, y, w, h, ref, value, sub):
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{CARD}" stroke="{INK}" stroke-width="1.5"/>')
        o.append(T(x, y - 10, ref, 12, INK, weight=700, mono=True))
        o.append(T(x + w, y - 10, esc(value), 12, MUTE, "end"))
        o.append(T(x + w / 2, y + h + 20, esc(sub), 10, FAINT, "middle", 500, True, ' letter-spacing="1"'))

    # J1, numbered as a DIP: 1 to 14 down the left, 15 to 28 up the right
    part(jx, jtop - 6, jw, 14 * RH + 12, "J1", "U1 socket plug", "DIP-28 · 0.3 IN")
    o.append(f'<path d="M{jx + jw / 2 - 11},{jtop - 6} a11,11 0 0 0 22,0" fill="{SUNKEN}" stroke="{INK}" stroke-width="1.5"/>')
    for r in rows:
        n = int(r["socket_pin"])
        left = n <= 14
        y = jtop + ((n - 1) if left else (28 - n)) * RH + RH / 2
        net = net_of.get(f"J1.{n}")
        edge = pin(jx if left else jx + jw, y, left, "", net, str(n))
        fx = edge + (-12 if left else 12)
        conf = f'<tspan font-family="{MONO}" font-size="9.5" fill="{FAINT}" letter-spacing="0.8"> {esc(r["confidence"].upper())}</tspan>'
        o.append(T(fx, y + 4.5, esc(r["traced_function"]) + ("  " if not net else "") + conf, 13, INK if net else FAINT, "end" if left else "start"))
    # A1
    part(ax, top - 6, aw, 16 * RH + 12, "A1", "Arduino Nano", "USB-C CLONE")
    for side, pads in ((True, NANO_LEFT), (False, NANO_RIGHT)):
        off = (16 - len(pads)) / 2
        for i, num in enumerate(pads):
            y = top + (i + off) * RH + RH / 2
            name = nano_names[num].replace("~{RESET}", "RST").replace("+5V", "5V")
            pin(ax if side else ax + aw, y, side, num, net_of.get(f"A1.{num}"), name, 600 if net_of.get(f"A1.{num}") else 400)
    # legend and notes
    ly = top + 16 * RH + 62
    o.append(f'<line x1="28" y1="{ly - 24}" x2="{W - 28}" y2="{ly - 24}" stroke="{LINE}"/>')
    x = 28
    for _, col, name in GROUPS:
        o.append(f'<rect x="{x}" y="{ly - 10}" width="12" height="12" fill="{col}"/>')
        o.append(T(x + 19, ly + 0.5, name, 12, MUTE))
        x += 19 + len(name) * 6.6 + 26
    o.append(f'<path d="M{x},{ly - 8} l8,8 m-8,0 l8,-8" stroke="{FAINT}" stroke-width="1.5"/>')
    o.append(T(x + 16, ly + 0.5, "no lead", 12, MUTE))
    o.append(T(28, ly + 30, "A tag is a net: the same name on J1 and on A1 is one lead. Names are S&lt;socket pin&gt;_&lt;Nano pin&gt;. "
               "Small numbers on A1 are its pad numbers.", 12, MUTE))
    o.append(T(W - 28, ly + 30, "hardware/beerctl-plug/beerctl-plug.kicad_sch", 10.5, FAINT, "end", 500, True))
    o.append("</svg>")
    (ROOT / "docs" / "img" / "schematic.svg").write_text("".join(o))



def verify(expected):
    cli = shutil.which("kicad-cli")
    if not cli:
        print("kicad-cli not found: schematic written, netlist check skipped")
        return 0
    sch = OUT / f"{NAME}.kicad_sch"
    with tempfile.TemporaryDirectory() as tmp:
        net = Path(tmp) / "out.net"
        subprocess.run([cli, "sch", "export", "netlist", "-o", str(net), str(sch)], check=True, capture_output=True)
        text = net.read_text()
        got = {}
        for m in re.finditer(r'\(net \(code "\d+"\) \(name "([^"]*)"\)(.*?)(?=\(net \(code|\Z)', text, re.S):
            nodes = {f"{r}.{p}" for r, p in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)', m.group(2))}
            nodes = {n for n in nodes if not n.startswith("#")}
            if len(nodes) > 1 or not m.group(1).startswith("unconnected-"):
                got[m.group(1).lstrip("/")] = nodes
    erc = run_erc(cli, sch)
    if got != expected:
        for k in sorted(set(got) | set(expected)):
            if got.get(k) != expected.get(k):
                print(f"MISMATCH {k}: csv {sorted(expected.get(k, []))} schematic {sorted(got.get(k, []))}")
        return 1
    print(f"netlist check passed: {len(got)} nets in the schematic match netlist.csv")
    return erc


def run_erc(cli, sch):
    """KiCad's electrical rules check; kicad-cli has it from KiCad 8."""
    import json
    with tempfile.TemporaryDirectory() as tmp:
        rep = Path(tmp) / "erc.json"
        subprocess.run([cli, "sch", "erc", "--format", "json", "--severity-all", "-o", str(rep), str(sch)], capture_output=True)
        if not rep.exists():
            print("this kicad-cli has no ERC command (needs KiCad 8 or later): ERC skipped")
            return 0
        found = [v for s in json.loads(rep.read_text()).get("sheets", []) for v in s.get("violations", [])
                 if v.get("type") not in ("lib_symbol_issues", "footprint_link_issues")]        # the stock symbol libraries may not be configured where this runs
    for v in found:
        print(f'KiCad ERC {v.get("severity")}: {v.get("description")}: ' + "; ".join(i.get("description", "") for i in v.get("items", [])))
    print(f"KiCad ERC: {len(found)} items")
    return 1 if any(v.get("severity") == "error" for v in found) else 0


if __name__ == "__main__":
    nets, rows, nano_names = build()
    figure(nets, rows, nano_names)
    sys.exit(verify(nets))
