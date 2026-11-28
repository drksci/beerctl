#!/usr/bin/env python3
"""Build the stacked adapter board for the finished plug from hardware/netlist.csv.

Writes hardware/beerctl-plug/beerctl-plug.kicad_pcb next to the schematic and
draws docs/img/adapter-board.svg. The Nano sits on top; a 28-pin plug hangs
underneath, between the Nano's rows, half a pitch along so that tracks leaving
the plug pass between the Nano's pads.

Needs nothing but Python. It checks its own copper for clearance and for
complete nets. If kicad-cli 8 or later is on the PATH it also runs KiCad's DRC.

    python3 tools/board.py

PROVISIONAL: the pin map is the bank 1 map until the sniff stage confirms it.
"""
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import schematic as sch

ROOT, HW, NAME, OUT = sch.ROOT, sch.HW, sch.NAME, sch.OUT
OX, OY = 130.0, 80.0             # board origin on the sheet: Nano pad 1
DX, DY = 3.81, 8.89              # plug pad 1 relative to Nano pad 1
SIG, PWR = 0.25, 0.4             # track widths, mm
VIA, VIA_DRILL = 0.6, 0.3
CLEAR = 0.2                      # minimum copper clearance checked here, mm
LANE0, LANE_STEP = 17.4, 0.9     # vertical lanes outside the Nano's A row
EDGE = (-2.6, -3.2, 28.2, 44.6)  # board outline: x1, y1, x2, y2


def pads(name):
    """Pad number -> (x, y, size, drill, shape) from a footprint in hardware/footprints/."""
    text = (HW / "footprints" / name).read_text()
    out = {}
    for m in re.finditer(r'\(pad\s+"?(\w+)"?\s+thru_hole\s+(\w+)\s*\(at\s+([-\d.]+)\s+([-\d.]+)[^)]*\)\s*'
                         r'\(size\s+([\d.]+)\s+[\d.]+\)\s*\(drill\s+([\d.]+)', text):
        n, shape, x, y, size, drill = m.groups()
        out[int(n)] = (float(x), float(y), float(size), float(drill), "rect" if shape != "oval" else "oval")
    return out


def route():
    """Return nets, pads and copper. Coordinates are relative to Nano pad 1, in mm."""
    nets, rows, nano_names = sch.build()
    nano, plug = pads("Arduino_Nano.kicad_mod"), pads("DIP-28_W7.62mm_Socket.kicad_mod")
    A = {n: (x, y) for n, (x, y, *_r) in nano.items()}
    J = {n: (DX + x, DY + y) for n, (x, y, *_r) in plug.items()}
    segs, vias = [], []          # (net, layer, width, x1, y1, x2, y2), (net, x, y)

    def path(net, layer, pts, width=SIG):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            segs.append((net, layer, width, x1, y1, x2, y2))

    lane = 0
    for net in sorted(nets):
        w = PWR if net in ("+5V", "GND") else SIG
        j = [int(n.split(".")[1]) for n in nets[net] if n.startswith("J1.")][0]
        a = sorted(int(n.split(".")[1]) for n in nets[net] if n.startswith("A1."))
        (jx, jy) = J[j]
        if net == "GND":
            a, extra = [29], 4                                   # plug to pad 29, then pad 29 to pad 4
            ex, ey = A[extra]
            path(net, "B.Cu", [A[29], (2.0, A[29][1]), (2.0, ey), (ex, ey)], w)
        ax, ay = A[a[0]]
        if j <= 14 and a[0] <= 15:                               # plug's left row to the D row beside it
            path(net, "F.Cu", [(jx, jy), (jx - 1.27, ay), (ax, ay)], w)
        elif j <= 14:                                            # plug's left row to the A row: under the Nano, on the back
            lx = 8.89 if j == 14 else 6.35
            if j == 13:                                          # would cross pin 14's track, so it finishes on the front
                path(net, "B.Cu", [(jx, jy), (lx, jy), (lx, ay)], w)
                vias.append((net, lx, ay))
                path(net, "F.Cu", [(lx, ay), (ax, ay)], w)
            else:
                path(net, "B.Cu", [(jx, jy), (lx, jy), (lx, ay), (ax, ay)], w)
        else:                                                    # plug's right row: out between the Nano's pads, along a lane, back in
            lx = LANE0 + lane * LANE_STEP
            lane += 1
            path(net, "F.Cu", [(jx, jy), (lx, jy)], w)
            path(net, "B.Cu", [(lx, jy), (lx, ay)], w)
            path(net, "F.Cu", [(lx, ay), (ax, ay)], w)
            vias += [(net, lx, jy), (net, lx, ay)]
    pad_net = {}
    for net, nodes in nets.items():
        for n in nodes:
            pad_net[n] = net
    return dict(nets=nets, rows=rows, nano_names=nano_names, nano=nano, plug=plug, A=A, J=J, segs=segs, vias=vias, pad_net=pad_net)


# ---------------------------------------------------------------- checks that need no KiCad
def seg_dist(a, b):
    """Shortest distance between two segments ((x1, y1, x2, y2) each)."""
    def pt_seg(px, py, x1, y1, x2, y2):
        dx, dy = x2 - x1, y2 - y1
        L = dx * dx + dy * dy
        t = 0 if L == 0 else max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L))
        return math.hypot(px - x1 - t * dx, py - y1 - t * dy)

    def cross(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    p1, p2, p3, p4 = a[:2], a[2:], b[:2], b[2:]
    if cross(p1, p2, p3) * cross(p1, p2, p4) < 0 and cross(p3, p4, p1) * cross(p3, p4, p2) < 0:
        return 0.0
    return min(pt_seg(*p1, *b), pt_seg(*p2, *b), pt_seg(*p3, *a), pt_seg(*p4, *a))


def check(b):
    """Clearance between copper of different nets, and every net in one piece. Returns a list of problems."""
    problems = []
    items = []                                                   # (net, layers, radius, segment)
    for net, layer, w, *xy in b["segs"]:
        items.append((net, {layer}, w / 2, tuple(xy)))
    for net, x, y in b["vias"]:
        items.append((net, {"F.Cu", "B.Cu"}, VIA / 2, (x, y, x, y)))
    for ref, pos, src in (("A1", b["A"], b["nano"]), ("J1", b["J"], b["plug"])):
        for n, (x, y) in pos.items():
            r = src[n][2] / 2 * (math.sqrt(2) if n == 1 else 1)        # pad 1 is square: use its corner
            items.append((b["pad_net"].get(f"{ref}.{n}", f"nc-{ref}.{n}"), {"F.Cu", "B.Cu"}, r, (x, y, x, y)))
    for i, (n1, l1, r1, s1) in enumerate(items):
        for n2, l2, r2, s2 in items[i + 1:]:
            if n1 != n2 and l1 & l2:
                gap = seg_dist(s1, s2) - r1 - r2
                if gap < CLEAR - 1e-6:
                    problems.append(f"clearance {gap:.3f} mm between {n1} and {n2} near ({s1[0]:.2f}, {s1[1]:.2f})")
    x1, y1, x2, y2 = EDGE
    for net, _l, r, s in items:
        for x, y in (s[:2], s[2:]):
            if min(x - x1, x2 - x, y - y1, y2 - y) - r < 0.5:
                problems.append(f"{net} is within 0.5 mm of the board edge at ({x:.2f}, {y:.2f})")
    for net, nodes in b["nets"].items():                         # connectivity: flood fill over touching copper
        mine = [it for it in items if it[0] == net]
        seen, todo = {0}, [0]
        while todo:
            k = todo.pop()
            for m, it in enumerate(mine):
                if m not in seen and it[1] & mine[k][1] and seg_dist(it[3], mine[k][3]) < 1e-6:
                    seen.add(m)
                    todo.append(m)
        if len(seen) != len(mine):
            problems.append(f"net {net} is not in one piece")
        if sum(1 for it in mine if it[3][:2] == it[3][2:] and it[2] > VIA / 2) != len(nodes):
            problems.append(f"net {net} does not reach all of its pads")
    return problems


# ---------------------------------------------------------------- KiCad board file
def write_pcb(b):
    uid, mm = sch.uid, sch.mm
    names = ["", "+5V", "GND"] + sorted(f"/{n}" for n in b["nets"] if n not in ("+5V", "GND"))
    pin_name = {"A1": {int(k): v for k, v in b["nano_names"].items()}, "J1": {n: f"Pin_{n}" for n in b["plug"]}}
    free = {}                                                    # unused pads get the net name KiCad gives them in the schematic
    for ref, src in (("A1", b["nano"]), ("J1", b["plug"])):
        for n in sorted(src):
            if f"{ref}.{n}" not in b["pad_net"]:
                free[f"{ref}.{n}"] = f'unconnected-({ref}-{pin_name[ref][n].replace("/", "{slash}")}-Pad{n})'
    names += list(free.values())
    code = {n.lstrip("/"): i for i, n in enumerate(names)}
    X, Y = (lambda v: mm(OX + v)), (lambda v: mm(OY + v))
    o = ['(kicad_pcb (version 20221018) (generator pcbnew)', '  (general (thickness 1.6))', '  (paper "A4")',
         '  (title_block\n    (title "beerctl plug adapter: Arduino Nano over the U1 socket")\n    (rev "provisional (bank 1 map)")\n'
         '    (comment 1 "Generated from hardware/netlist.csv by tools/board.py")\n'
         '    (comment 2 "Do not order until the sniff stage confirms the pin map")\n  )',
         '  (layers\n    (0 "F.Cu" signal)\n    (31 "B.Cu" signal)\n    (36 "B.SilkS" user "B.Silkscreen")\n    (37 "F.SilkS" user "F.Silkscreen")\n'
         '    (38 "B.Mask" user)\n    (39 "F.Mask" user)\n    (44 "Edge.Cuts" user)\n    (46 "B.CrtYd" user "B.Courtyard")\n'
         '    (47 "F.CrtYd" user "F.Courtyard")\n    (48 "B.Fab" user)\n    (49 "F.Fab" user)\n  )',
         '  (setup (pad_to_mask_clearance 0))']
    o += [f'  (net {i} "{n}")' for i, n in enumerate(names)]

    def footprint(ref, lib, value, src, ox, oy, layer, pin_names, descr):
        silk, fab = ("F.SilkS", "F.Fab") if layer == "F.Cu" else ("B.SilkS", "B.Fab")
        mirror = "" if layer == "F.Cu" else " (justify mirror)"
        xs, ys = [p[0] for p in src.values()], [p[1] for p in src.values()]
        f = [f'  (footprint "{lib}" (layer "{layer}")\n    (tstamp {uid("fp", ref)})\n    (at {X(ox)} {Y(oy)})',
             f'    (descr "{descr}")', f'    (path "/{uid("sym", ref)}")',
             f'    (fp_text reference "{ref}" (at {mm(sum(xs) / len(xs))} {mm(min(ys) - 2.2)}) (layer "{silk}")\n'
             f'      (effects (font (size 1 1) (thickness 0.15)){mirror})\n      (tstamp {uid("fpref", ref)})\n    )',
             f'    (fp_text value "{value}" (at {mm(sum(xs) / len(xs))} {mm(max(ys) + 2.2)}) (layer "{fab}")\n'
             f'      (effects (font (size 1 1) (thickness 0.15)){mirror})\n      (tstamp {uid("fpval", ref)})\n    )']
        x1, y1, x2, y2 = min(xs) - 1.27, min(ys) - 1.27, max(xs) + 1.27, max(ys) + 1.27
        for k, (a, c) in enumerate((((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1)))):
            f.append(f'    (fp_line (start {mm(a[0])} {mm(a[1])}) (end {mm(c[0])} {mm(c[1])})\n'
                     f'      (stroke (width 0.12) (type solid)) (layer "{fab}") (tstamp {uid("fpl", ref, k)}))')
        f.append(f'    (fp_circle (center {mm(x1 - 0.6)} {mm(src[1][1])}) (end {mm(x1 - 0.3)} {mm(src[1][1])})\n'
                 f'      (stroke (width 0.3) (type solid)) (fill solid) (layer "{silk}") (tstamp {uid("fpc", ref)}))')
        for n in sorted(src):
            x, y, size, drill, _shape = src[n]
            net = b["pad_net"].get(f"{ref}.{n}") or free.get(f"{ref}.{n}")
            netx = f' (net {code[net]} "{names[code[net]]}")' if net else ""
            shape = "rect" if n == 1 else "oval"
            f.append(f'    (pad "{n}" thru_hole {shape} (at {mm(x)} {mm(y)}) (size {mm(size)} {mm(size)}) (drill {mm(drill)}) '
                     f'(layers "*.Cu" "*.Mask"){netx} (pinfunction "{pin_names[n]}") (tstamp {uid("pad", ref, n)}))')
        f.append("  )")
        o.append("\n".join(f))

    footprint("A1", "Module:Arduino_Nano", "Arduino Nano (USB-C clone)", b["nano"], 0, 0, "F.Cu",
              pin_name["A1"], "Arduino Nano on socket strips, component side up, USB at the pad 1 end")
    footprint("J1", "Package_DIP:DIP-28_W7.62mm_Socket", "U1 socket plug (DIP-28, 0.3 in)", b["plug"], DX, DY, "F.Cu",
              pin_name["J1"], "Machined pin strips soldered so the pins point down, out of the back of the board, into the U1 socket")
    x1, y1, x2, y2 = EDGE
    o.append(f'  (gr_rect (start {X(x1)} {Y(y1)}) (end {X(x2)} {Y(y2)})\n    (stroke (width 0.1) (type default)) (fill none) (layer "Edge.Cuts") (tstamp {uid("edge")}))')
    for k, (text, x, y, rot, layer, size) in enumerate((
            ("beerctl plug adapter", 26.2, 20.7, 90, "F.SilkS", 1.2),
            ("PROVISIONAL bank 1 map", 24.4, 20.7, 90, "F.SilkS", 0.9),
            ("USB", 2.6, -2.2, 0, "F.SilkS", 1.0),
            ("U1 notch", 7.62, 5.6, 0, "B.SilkS", 1.0),
            ("PINS THIS SIDE", 7.62, 25.4, 90, "B.SilkS", 1.0))):
        mirror = " (justify mirror)" if layer.startswith("B") else ""
        o.append(f'  (gr_text "{text}" (at {X(x)} {Y(y)} {rot}) (layer "{layer}") (tstamp {uid("txt", k)})\n'
                 f'    (effects (font (size {size} {size}) (thickness {mm(size * 0.15)})){mirror})\n  )')
    for k, (net, layer, w, sx, sy, ex, ey) in enumerate(b["segs"]):
        o.append(f'  (segment (start {X(sx)} {Y(sy)}) (end {X(ex)} {Y(ey)}) (width {mm(w)}) (layer "{layer}") (net {code[net]}) (tstamp {uid("seg", k)}))')
    for k, (net, x, y) in enumerate(b["vias"]):
        o.append(f'  (via (at {X(x)} {Y(y)}) (size {VIA}) (drill {VIA_DRILL}) (layers "F.Cu" "B.Cu") (net {code[net]}) (tstamp {uid("via", k)}))')
    o.append(")")
    (OUT / f"{NAME}.kicad_pcb").write_text("\n".join(o) + "\n")


# ---------------------------------------------------------------- picture, in the guide's figure style
def figure(b):
    INK, MUTE, FAINT, LINE, SUNKEN, CARD, MONO = sch.INK, sch.MUTE, sch.FAINT, sch.LINE, sch.SUNKEN, sch.CARD, sch.MONO
    func = {f'J1.{r["socket_pin"]}': r["traced_function"] for r in b["rows"]}
    colour = {net: sch.group(next(func[n] for n in nodes if n in func))[0] for net, nodes in b["nets"].items()}
    HALO = f' stroke="{CARD}" stroke-width="3.5" paint-order="stroke" stroke-linejoin="round"'
    K = 15.0                                                     # px per mm
    x1, y1, x2, y2 = EDGE
    bw, bh = (y2 - y1) * K, (x2 - x1) * K                        # drawn turned a quarter: board length runs across the page
    W, H = 1280, 96 + 2 * bh + 250
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H:.0f}" role="img" aria-label="Stacked adapter board, front and back copper" '
         f'font-family="Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif">', f'<rect width="{W}" height="{H:.0f}" fill="{SUNKEN}"/>']

    def T(x, y, t, size=13, fill=INK, anchor="start", weight=400, mono=False, extra=""):
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"'
                + (f' font-family="{MONO}"' if mono else "") + f'{extra}>{t}</text>')
    o.append(T(28, 38, "ADAPTER BOARD", 10.5, MUTE, weight=500, mono=True, extra=' letter-spacing="1.6"'))
    o.append(T(28, 68, "Nano over the plug", 26, INK, weight=800, extra=' letter-spacing="-0.8"'))
    o.append(T(290, 68, f"two copper layers, {(y2 - y1):.1f} × {(x2 - x1):.1f} mm, seen from the Nano side", 14, MUTE))
    o.append(f'<rect x="{W - 320}" y="42" width="292" height="30" fill="none" stroke="#c27a00" stroke-width="1.5"/>')
    o.append(T(W - 174, 61.5, "PROVISIONAL · BANK 1 PIN MAP", 10.5, "#c27a00", "middle", 600, True, ' letter-spacing="1.2"'))
    o.append(f'<line x1="28" y1="88" x2="{W - 28}" y2="88" stroke="{LINE}"/>')
    bx = (W - bw) / 2

    def view(top, layer, title, sub):
        P = lambda x, y: (bx + (y - y1) * K, top + (x2 - x) * K)   # quarter turn: USB end to the left, D row at the bottom
        o.append(T(28, top + 14, title, 10.5, MUTE, weight=500, mono=True, extra=' letter-spacing="1.6"'))
        for i, line in enumerate(sub):
            o.append(T(28, top + 38 + i * 18, line, 12.5, MUTE))
        o.append(f'<rect x="{bx:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{CARD}" stroke="{INK}" stroke-width="1.5"/>')
        nx, ny = P(16.51, -3.0)                                    # Nano body outline, dashed
        o.append(f'<rect x="{nx:.1f}" y="{ny:.1f}" width="{41.6 * K:.1f}" height="{17.78 * K:.1f}" fill="none" stroke="{LINE}" stroke-width="1.5" stroke-dasharray="6 5"/>')
        o.append(T(*P(7.62, -2.0), "USB", 10, FAINT, "middle", 500, True, ' letter-spacing="1"'))
        for net, lay, w, sx, sy, ex, ey in b["segs"]:
            if lay == layer:
                (ax, ay), (cx, cy) = P(sx, sy), P(ex, ey)
                o.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{cx:.1f}" y2="{cy:.1f}" stroke="{colour[net]}" stroke-width="{max(w * K, 4):.1f}" stroke-linecap="round"/>')
        for net, x, y in b["vias"]:
            cx, cy = P(x, y)
            o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{VIA / 2 * K:.1f}" fill="{CARD}" stroke="{colour[net]}" stroke-width="2"/>')
        for ref, pos, src in (("A1", b["A"], b["nano"]), ("J1", b["J"], b["plug"])):
            for n, (x, y) in pos.items():
                cx, cy = P(x, y)
                net = b["pad_net"].get(f"{ref}.{n}")
                r = src[n][2] / 2 * K
                col = colour[net] if net else LINE
                o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{col if net else CARD}" stroke="{col}" stroke-width="1.5"/>')
                o.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{src[n][3] / 2 * K:.1f}" fill="{SUNKEN}"/>')
                if ref == "A1":
                    name = b["nano_names"][str(n)].replace("~{RESET}", "RST").replace("+5V", "5V").split("/")[0]
                    dy = 27 if n <= 15 else -19
                    o.append(T(cx, cy + dy, name, 9.5, INK if net else FAINT, "middle", 600 if net else 400, True, HALO))
                else:
                    dy = -17 if n <= 14 else 25
                    o.append(T(cx, cy + dy, str(n), 9.5, INK if net else FAINT, "middle", 600 if net else 400, True, HALO))
    view(112, "F.Cu", "FRONT COPPER", ["Nano side.", "Plug pins 1 to 12 step", "across to D2 to D12."])
    view(112 + bh + 46, "B.Cu", "BACK COPPER", ["Seen through the board.", "Lanes beside the A row,", "and 5 V, A0 and A1", "under the Nano."])
    ly = 112 + 2 * bh + 46 + 54
    o.append(f'<line x1="28" y1="{ly - 24:.1f}" x2="{W - 28}" y2="{ly - 24:.1f}" stroke="{LINE}"/>')
    x = 28
    for _k, col, name in sch.GROUPS:
        o.append(f'<rect x="{x}" y="{ly - 10:.1f}" width="12" height="12" fill="{col}"/>')
        o.append(T(x + 19, ly + 0.5, name, 12, MUTE))
        x += 19 + len(name) * 6.6 + 26
    o.append(f'<circle cx="{x + 6}" cy="{ly - 4:.1f}" r="4.5" fill="{CARD}" stroke="{FAINT}" stroke-width="2"/>')
    o.append(T(x + 19, ly + 0.5, "via", 12, MUTE))
    o.append(T(28, ly + 30, "Inner pads are the plug, numbered as U1. Outer pads are the Nano. The plug sits half a pitch along, so its tracks pass between the Nano's pads.", 12, MUTE))
    o.append(T(28, ly + 50, "The dashed outline is the Nano. Plug pins leave the back of the board; the Nano stands on socket strips on the front.", 12, MUTE))
    o.append(T(W - 28, ly + 76, "hardware/beerctl-plug/beerctl-plug.kicad_pcb", 10.5, FAINT, "end", 500, True))
    o.append("</svg>")
    (ROOT / "docs" / "img" / "adapter-board.svg").write_text("".join(o))


def kicad_drc():
    cli = shutil.which("kicad-cli")
    if not cli:
        print("kicad-cli not found: KiCad DRC skipped")
        return 0
    with tempfile.TemporaryDirectory() as tmp:
        rep = Path(tmp) / "drc.json"
        r = subprocess.run([cli, "pcb", "drc", "--format", "json", "--schematic-parity", "--severity-all", "-o", str(rep),
                            str(OUT / f"{NAME}.kicad_pcb")], capture_output=True, text=True)
        if not rep.exists():
            print("this kicad-cli has no DRC command (needs KiCad 8 or later): KiCad DRC skipped")
            return 0
        d = json.loads(rep.read_text())
    found = [(k, v) for k in ("violations", "unconnected_items", "schematic_parity") for v in d.get(k, [])
             if v.get("type") != "lib_footprint_issues"]         # the stock footprint libraries may not be configured where this runs
    for k, v in found:
        print(f'KiCad DRC {k}: {v.get("severity")}: {v.get("description")}: ' + "; ".join(i.get("description", "") for i in v.get("items", [])))
    print(f"KiCad DRC: {len(found)} items")
    return 1 if any(v.get("severity") == "error" for _k, v in found) else 0


if __name__ == "__main__":
    board = route()
    problems = check(board)
    for p in problems:
        print("PROBLEM", p)
    write_pcb(board)
    figure(board)
    if not problems:
        print(f'own checks passed: {len(board["nets"])} nets complete, clearance at least {CLEAR} mm')
    sys.exit(kicad_drc() or (1 if problems else 0))
