#!/usr/bin/env python3
"""Build the KiCad schematic of the finished plug from hardware/netlist.csv.

Writes hardware/beerctl-plug/beerctl-plug.kicad_sch (and a minimal .kicad_pro).
Needs nothing but Python. If kicad-cli is on the PATH it also checks the
schematic's netlist against the CSV and exports docs/img/schematic.svg.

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
CROP = (20, 16, 205, 128)   # part of the A4 sheet shown in docs/img/schematic.svg, mm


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
    return nets


def verify_and_export(expected):
    cli = shutil.which("kicad-cli")
    if not cli:
        print("kicad-cli not found: schematic written, netlist check and SVG export skipped")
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
        svgdir = Path(tmp) / "svg"
        subprocess.run([cli, "sch", "export", "svg", "-o", str(svgdir), "--exclude-drawing-sheet", "--no-background-color",
                        str(sch)], check=True, capture_output=True)
        svg = next(svgdir.glob("*.svg")).read_text()
        svg = re.sub(r'width="[\d.]+mm" height="[\d.]+mm" viewBox="[^"]*"', f'viewBox="{CROP[0]} {CROP[1]} {CROP[2]} {CROP[3]}"', svg, count=1)
        svg = re.sub(r"<title>.*?</title>", "<title>beerctl finished plug schematic</title>", svg, count=1)   # drop the export date
        (ROOT / "docs" / "img" / "schematic.svg").write_text(svg)
    if got != expected:
        for k in sorted(set(got) | set(expected)):
            if got.get(k) != expected.get(k):
                print(f"MISMATCH {k}: csv {sorted(expected.get(k, []))} schematic {sorted(got.get(k, []))}")
        return 1
    print(f"netlist check passed: {len(got)} nets in the schematic match netlist.csv")
    return 0


if __name__ == "__main__":
    sys.exit(verify_and_export(build()))
