#!/usr/bin/env python3
"""Lay the finished plug out on pad-per-hole perfboard, from hardware/netlist.csv.

No fabricated board: everything sits on the 2.54 mm grid of an off-the-shelf
experimenters board. Writes hardware/perfboard.csv (one row per joint to make)
and draws docs/img/perfboard.svg. Needs nothing but Python.

    python3 tools/perfboard.py

Grid: columns run across the board, rows along it. The Nano's rows are in
columns 0 and 6. The plug's rows are in columns 1 and 4, three rows along, so
plug pins 6 to 12 land right beside D6 to D12.

PROVISIONAL: the pin map is the bank 1 map until the sniff stage confirms it.
"""
import sys

import schematic as sch

ROOT, HW = sch.ROOT, sch.HW
NANO_COLS, PLUG_COLS, PLUG_ROW0 = (0, 6), (1, 4), 3
COLS, ROWS = range(-1, 8), range(-1, 18)        # the piece of board to cut: 9 by 19 holes


def layout():
    nets, rows, nano_names = sch.build()
    A = {n: ((NANO_COLS[0], n - 1) if n <= 15 else (NANO_COLS[1], 30 - n)) for n in range(1, 31)}
    J = {n: ((PLUG_COLS[0], PLUG_ROW0 + n - 1) if n <= 14 else (PLUG_COLS[1], PLUG_ROW0 + 28 - n)) for n in range(1, 29)}
    func = {int(r["socket_pin"]): r["traced_function"] for r in rows}
    links = []
    for net in sorted(nets, key=lambda k: min(int(n.split(".")[1]) for n in nets[k] if n.startswith("J1."))):
        j = [int(n.split(".")[1]) for n in nets[net] if n.startswith("J1.")][0]
        a = sorted(int(n.split(".")[1]) for n in nets[net] if n.startswith("A1."))
        a = 29 if net == "GND" else a[0]          # the Nano joins its two GND pins itself; one link is enough
        (c1, r1), (c2, r2) = J[j], A[a]
        dc, dr = abs(c1 - c2), abs(r1 - r2)
        kind = "solder bridge" if dc + dr == 1 else "bare link" if max(dc, dr) == 1 else "insulated wire"
        name = nano_names[str(a)].replace("+5V", "5V")
        links.append(dict(net=net, plug=j, nano_pad=a, nano=name, kind=kind, a=J[j], b=A[a], func=func[j],
                          mm=round(2.54 * (dc + dr) + (6 if kind == "insulated wire" else 0))))
    return dict(nets=nets, rows=rows, nano_names=nano_names, A=A, J=J, links=links)


def check(b):
    """Every part on the grid in its own hole, and no bridge where there should be none. Returns problems and warnings."""
    problems, warnings = [], []
    holes = {}
    for ref, pos in (("A1", b["A"]), ("J1", b["J"])):
        for n, h in pos.items():
            if h in holes:
                problems.append(f"{ref}.{n} and {holes[h]} share hole {h}")
            if h[0] not in COLS or h[1] not in ROWS:
                problems.append(f"{ref}.{n} is off the board at {h}")
            holes[h] = f"{ref}.{n}"
    pad_net = {node: net for net, nodes in b["nets"].items() for node in nodes}
    if len(b["links"]) != len(b["nets"]):
        problems.append("not every net has a link")
    for (c, r), node in sorted(holes.items()):                    # neighbours that touch by accident are the real risk on perfboard
        for other in (holes.get((c + 1, r)), holes.get((c, r + 1))):
            if other and node[:2] != other[:2]:
                n1, n2 = pad_net.get(node), pad_net.get(other)
                if n1 != n2 and (n1 in ("+5V", "GND") or n2 in ("+5V", "GND")):
                    warnings.append(f"{node} ({n1 or 'no lead'}) is next to {other} ({n2 or 'no lead'}): must not bridge")
    return problems, warnings


def write_csv(b):
    out = ["net,plug_pin,nano_pin,nano_pad,joint,from_hole,to_hole,wire_mm,traced_function"]
    for k in b["links"]:
        hole = lambda h: f"c{h[0]} r{h[1]}"
        out.append(f'{k["net"]},{k["plug"]},{k["nano"]},{k["nano_pad"]},{k["kind"]},{hole(k["a"])},{hole(k["b"])},'
                   f'{k["mm"] if k["kind"] == "insulated wire" else ""},{k["func"]}')
    (HW / "perfboard.csv").write_text("\n".join(out) + "\n")


def figure(b):
    INK, MUTE, FAINT, LINE, SUNKEN, CARD, MONO = sch.INK, sch.MUTE, sch.FAINT, sch.LINE, sch.SUNKEN, sch.CARD, sch.MONO
    colour = {k["net"]: sch.group(k["func"])[0] for k in b["links"]}
    pad_net = {node: net for net, nodes in b["nets"].items() for node in nodes}
    HALO = f' stroke="{CARD}" stroke-width="3.5" paint-order="stroke" stroke-linejoin="round"'
    G = 38.0                                                      # px per hole
    bw, bh = len(ROWS) * G, len(COLS) * G                         # board drawn with its length across the page
    W = 1280
    top1 = 124
    top2 = top1 + bh + 64
    stack_top = top2 + bh + 64
    H = stack_top + 250
    bx = 330
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H:.0f}" role="img" aria-label="Perfboard layout for the finished plug" '
         f'font-family="Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif">', f'<rect width="{W}" height="{H:.0f}" fill="{SUNKEN}"/>']

    def T(x, y, t, size=13, fill=INK, anchor="start", weight=400, mono=False, extra=""):
        return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"'
                + (f' font-family="{MONO}"' if mono else "") + f'{extra}>{t}</text>')
    o.append(T(28, 38, "PERFBOARD BUILD", 10.5, MUTE, weight=500, mono=True, extra=' letter-spacing="1.6"'))
    o.append(T(28, 68, "No board to order", 26, INK, weight=800, extra=' letter-spacing="-0.8"'))
    o.append(T(268, 68, f"pad-per-hole board cut to {len(ROWS)} × {len(COLS)} holes, every part on the 2.54 mm grid", 14, MUTE))
    o.append(f'<rect x="{W - 320}" y="42" width="292" height="30" fill="none" stroke="#c27a00" stroke-width="1.5"/>')
    o.append(T(W - 174, 61.5, "PROVISIONAL · BANK 1 PIN MAP", 10.5, "#c27a00", "middle", 600, True, ' letter-spacing="1.2"'))
    o.append(f'<line x1="28" y1="88" x2="{W - 28}" y2="88" stroke="{LINE}"/>')

    def view(top, mirrored, title, sub):
        """Top view: column 6 (A row) at the top. Solder side: the board flipped about its long axis, so column 0 is at the top."""
        def P(h):
            c, r = h
            cy = (c - COLS[0]) if mirrored else (COLS[-1] - c)
            return bx + (r - ROWS[0] + 0.5) * G, top + (cy + 0.5) * G
        o.append(T(28, top + 14, title, 10.5, MUTE, weight=500, mono=True, extra=' letter-spacing="1.6"'))
        for i, line in enumerate(sub):
            o.append(T(28, top + 40 + i * 18, line, 12.5, MUTE))
        o.append(f'<rect x="{bx}" y="{top}" width="{bw}" height="{bh}" fill="{CARD}" stroke="{INK}" stroke-width="1.5"/>')
        for c in COLS:
            for r in ROWS:
                x, y = P((c, r))
                o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.2" fill="none" stroke="{LINE}" stroke-width="1.2"/>')
        if not mirrored:                                           # outlines of the parts
            (x1, y1), (x2, y2) = P((6, -1)), P((0, 15))
            o.append(f'<rect x="{x1 - G * 0.25:.1f}" y="{y1 - G * 0.5:.1f}" width="{x2 - x1 + G * 0.25:.1f}" height="{y2 - y1 + G:.1f}" fill="none" stroke="{FAINT}" stroke-width="1.5" stroke-dasharray="6 5"/>')
            o.append(T(x1 + 6, (y1 + y2) / 2 + 4, "USB", 10, FAINT, "middle", 500, True, ' letter-spacing="1"'))
            (x1, y1), (x2, y2) = P((4, 3)), P((1, 16))
            o.append(f'<rect x="{x1 - G * 0.5:.1f}" y="{y1 - G * 0.5:.1f}" width="{x2 - x1 + G:.1f}" height="{y2 - y1 + G:.1f}" fill="none" stroke="{INK}" stroke-width="1.2" stroke-dasharray="2 4"/>')
        else:
            for k in sorted(b["links"], key=lambda k: k["kind"] != "insulated wire"):
                (x1, y1), (x2, y2) = P(k["a"]), P(k["b"])
                col = colour[k["net"]]
                if k["kind"] == "insulated wire":                  # point to point, as the wire will lie
                    o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{CARD}" stroke-width="7" stroke-linecap="round"/>')
                    o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="3.5" stroke-linecap="round"/>')
                else:
                    o.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{11 if k["kind"] == "solder bridge" else 5}" stroke-linecap="round"/>')
        for ref, pos in (("A1", b["A"]), ("J1", b["J"])):
            for n, h in pos.items():
                x, y = P(h)
                net = pad_net.get(f"{ref}.{n}")
                col = colour.get(net, LINE)
                o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="9.5" fill="{col if net else CARD}" stroke="{col if net else FAINT}" stroke-width="1.5"/>')
                o.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="{SUNKEN}"/>')
                if ref == "A1":
                    name = b["nano_names"][str(n)].replace("~{RESET}", "RST").replace("+5V", "5V").split("/")[0]
                    outer_up = (h[0] == 6) != mirrored
                    o.append(T(x, y + (-17 if outer_up else 26), name, 9.5, INK if net else FAINT, "middle", 600 if net else 400, True))
                elif not mirrored:
                    o.append(T(x, y + (26 if h[0] == 4 else -17), str(n), 9.5, INK if net else FAINT, "middle", 600 if net else 400, True, HALO))
                else:
                    o.append(T(x, y + 3.5, str(n), 8.5, "#ffffff" if net else FAINT, "middle", 700, True))
    view(top1, False, "1 · PARTS, FROM ABOVE",
         ["Dashed: the Nano, on top.", "Dotted: the plug, hanging", "underneath, one hole", "off-centre.", "",
          "Numbers are U1 pins."])
    view(top2, True, "2 · JOINTS, SOLDER SIDE",
         ["The board turned over,", "D row now at the top.", "", "Fat bar: bridge two", "neighbouring pads.",
          "Thin bar: bare link.", "Line: insulated wire."])
    # side view of the stack
    o.append(T(28, stack_top + 14, "3 · THE STACK, FROM THE SIDE", 10.5, MUTE, weight=500, mono=True, extra=' letter-spacing="1.6"'))
    sx, sw, y = bx, 440, stack_top + 34
    layers = [("Arduino Nano", "Its own pins soldered through the board, or pushed into HM3230 socket strips.", 30, "#0b5394", "#ffffff", 30),
              ("perfboard, copper side down", "Bridges, links and wires go on the copper side, then the posts.", 16, "#b08d57", INK, 0),
              ("", "28 wire posts soldered to the board, about 8 mm below it, like the legs of a chip.", 30, None, INK, 0),
              ("2 × PI6454 machined sockets", "The plug from the Deliver stage. The posts push into its cups.", 26, "#46443f", "#ffffff", 80),
              ("PI6510 riser", "Stays under the plug.", 22, "#141413", "#ffffff", 80),
              ("U1 socket on the main board", "", 22, "#8a877f", "#ffffff", 80)]
    for name, note, h, fill, tcol, inset in layers:
        if fill:
            o.append(f'<rect x="{sx + inset}" y="{y}" width="{sw - 2 * inset}" height="{h}" fill="{fill}"/>')
            o.append(T(sx + sw / 2, y + h / 2 + 4.5, name, 12, tcol, "middle", 600))
        else:
            for i in range(14):
                px = sx + 96 + i * ((sw - 192) / 13)
                o.append(f'<line x1="{px:.1f}" y1="{y}" x2="{px:.1f}" y2="{y + h}" stroke="#b8860b" stroke-width="2.5"/>')
        if note:
            o.append(T(sx + sw + 24, y + h / 2 + 4.5, note, 12.5, MUTE))
        y += h + 3
    ly = H - 34
    o.append(T(28, ly, "Untested. Check the height over U1, and that a post grips in a cup, before making all 28.", 12, MUTE))
    o.append(T(W - 28, ly, "hardware/perfboard.csv", 10.5, FAINT, "end", 500, True))
    o.append("</svg>")
    (ROOT / "docs" / "img" / "perfboard.svg").write_text("".join(o))


if __name__ == "__main__":
    board = layout()
    problems, warnings = check(board)
    for p in problems:
        print("PROBLEM", p)
    for w in warnings:
        print("careful:", w)
    write_csv(board)
    figure(board)
    kinds = {}
    for k in board["links"]:
        kinds[k["kind"]] = kinds.get(k["kind"], 0) + 1
    print("perfboard: " + ", ".join(f"{v} × {k}" for k, v in sorted(kinds.items())) + ("" if problems else "; all parts on the grid"))
    sys.exit(1 if problems else 0)
