#!/usr/bin/env python3
"""Builds docs/BUILD-GUIDE.html and docs/BUILD-GUIDE.pdf (figures are inline SVG).

Usage: python3 tools/guide.py
PDF export uses headless Google Chrome.
"""
import html
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
CHROME = next((c for c in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/opt/pw-browsers/chromium",
                            shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser"))
               if c and Path(c).exists()), "google-chrome")

COL = {
    "seg": "#d9730d", "dig": "#1f6feb", "load": "#c2338b", "buz": "#8a3ffc",
    "ntc": "#0e8a8a", "pwr": "#b8860b", "gnd": "#141413", "unk": "#6e7781", "open": "#aab2bd",
}
GROUP_NAME = {
    "seg": "display segments", "dig": "display digits / key line", "load": "loads (compressor, fans, light)",
    "buz": "buzzer", "ntc": "temperature sensor", "pwr": "5 V", "gnd": "ground",
    "unk": "unknown", "open": "leave open",
}

# socket pin -> (what the trace says, group, Nano pin on the rig, confidence)
PINS = {
    1: ("load driver input", "load", "D2", "likely"),
    2: ("load driver input", "load", "D3", "likely"),
    3: ("load driver input", "load", "D4", "likely"),
    4: ("load driver input", "load", "D5", "likely"),
    5: ("5 V supply (VDD)", "pwr", "none on rig", "confirmed"),
    6: ("load driver or segment", "load", "D6", "traced to bus"),
    7: ("load driver or segment", "load", "D7", "traced to bus"),
    8: ("buzzer (Q4)", "buz", "D8", "traced"),
    9: ("segment", "seg", "D9", "likely"),
    10: ("segment", "seg", "D10", "likely"),
    11: ("segment", "seg", "D11", "likely"),
    12: ("segment", "seg", "D12", "likely"),
    13: ("segment or sensor", "seg", "A0", "likely"),
    14: ("segment or sensor", "seg", "A1", "likely"),
    15: ("temperature sensor (NTC)", "ntc", "A6", "traced"),
    16: ("display digit or key line", "dig", "A2", "traced"),
    17: ("display digit or key line", "dig", "A3", "traced"),
    18: ("display digit or key line", "dig", "A4", "traced"),
    19: ("display digit or key line", "dig", "A5", "traced"),
    20: ("display digit or key line", "dig", "A7", "likely"),
    21: ("oscillator", "open", "none", "local part"),
    22: ("oscillator", "open", "none", "local part"),
    23: ("reset", "open", "none", "local part"),
    24: ("ground (VSS)", "gnd", "GND", "confirmed"),
    25: ("load driver input", "load", "D2 (bank 2)", "traced to bus"),
    26: ("unknown", "unk", "D3 (bank 2)", "not visible"),
    27: ("load driver input", "load", "D4 (bank 2)", "traced to bus"),
    28: ("load driver input", "load", "D5 (bank 2)", "traced to bus"),
}

# Jaycar parts: title, price and stock line read from each product page on 28 Nov 2026.
# (name, cat no., URL slug, price, qty, why)
J = "https://www.jaycar.com.au/"
PARTS = [
    ("28-pin IC socket, 300 mil (narrow)", "PI6510", "28-pin-production-low-cost-ic-socket-300mil", 0.75, 2,
     "One takes the jumper pins on the rig and gets stretched. The other is the permanent riser under the plug."),
    ("14-pin machined-pin IC socket", "PI6454", "14-pin-gold-insert-machined-pin-ic-socket", 1.40, 2,
     "End to end they are the 28-pin plug: a lead is soldered into each cup."),
    ("Jumper lead mixed pack, 100 pieces", "WC6027", "jumper-lead-mixed-pack-100-pieces", 19.50, 1,
     "28 plug-plug leads for the rig; 21 plug-socket leads that end up as the plug's wiring."),
    ("Mini breadboard, 170 tie points", "PB8817", "", 6.50, 1,
     "Holds the old chip while the Nano listens to it. Rig only."),
]


def esc(s):
    return html.escape(str(s))


# ---------------------------------------------------------------- figures
def fig_board():
    """Annotated top view of the main board."""
    marks = [
        (190, 250, 1), (370, 262, 2), (640, 345, 3), (685, 180, 4), (785, 148, 5),
        (1035, 150, 6), (1120, 318, 7), (1315, 158, 8), (1540, 158, 9), (1455, 350, 10), (1860, 322, 11),
    ]
    out = ['<svg viewBox="0 0 2000 500" role="img" aria-label="Main board, top view">',
           '<image href="main-board-top.jpg" width="2000" height="500"/>',
           '<rect x="926" y="258" width="388" height="118" fill="none" stroke="#ffd33d" stroke-width="7" rx="6"/>',
           '<circle cx="944" cy="384" r="11" fill="#ffd33d" stroke="#0c0c0b" stroke-width="3"/>']
    for x, y, n in marks:
        out.append(f'<circle cx="{x}" cy="{y}" r="30" fill="#0c0c0b" stroke="#fff" stroke-width="4"/>'
                   f'<text x="{x}" y="{y + 12}" text-anchor="middle" font-size="34" font-weight="700" fill="#fff">{n}</text>')
    out.append("</svg>")
    return "".join(out)


def fig_socket():
    """U1 socket, top view, with what each pin is and where its lead goes."""
    W, H, rh, top = 980, 440, 27.5, 58
    cx, bw = W / 2, 150
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="U1 socket pin map">']
    o.append(f'<rect x="{cx - bw / 2}" y="{top - 22}" width="{bw}" height="{14 * rh + 14}" rx="8" fill="#141413"/>')
    o.append(f'<circle cx="{cx}" cy="{top - 22}" r="13" fill="#fff"/>')
    o.append(f'<text x="{cx}" y="{top + 7 * rh - 10}" text-anchor="middle" fill="#fff" font-size="22" font-weight="700">U1</text>')
    o.append(f'<text x="{cx}" y="{top + 7 * rh + 12}" text-anchor="middle" fill="#cbc7be" font-size="12">top view</text>')
    o.append(f'<text x="{cx - bw / 2 - 250}" y="24" text-anchor="middle" font-size="12" fill="#595854">what the board trace says</text>')
    o.append(f'<text x="{cx - bw / 2 - 50}" y="24" text-anchor="end" font-size="12" fill="#595854">rig lead</text>')
    o.append(f'<text x="{cx + bw / 2 + 50}" y="24" font-size="12" fill="#595854">rig lead</text>')
    o.append(f'<text x="{cx + bw / 2 + 250}" y="24" text-anchor="middle" font-size="12" fill="#595854">what the board trace says</text>')
    for n in range(1, 29):
        left = n <= 14
        row = n - 1 if left else 28 - n
        y = top + row * rh
        func, grp, nano, _ = PINS[n]
        c = COL[grp]
        sx = cx - bw / 2 if left else cx + bw / 2
        d = -1 if left else 1
        o.append(f'<rect x="{sx - 9 if left else sx - 9}" y="{y - 7}" width="18" height="14" fill="#cbc7be" stroke="#595854"/>')
        o.append(f'<text x="{sx - d * 22}" y="{y + 5}" text-anchor="middle" fill="#fff" font-size="14" font-weight="600">{n}</text>')
        # lead tag
        tx = sx + d * 22
        tw = 88
        x0 = tx if not left else tx - tw
        dashed = ' stroke-dasharray="4 3"' if nano.startswith("none") else ""
        o.append(f'<line x1="{sx + d * 9}" y1="{y}" x2="{tx}" y2="{y}" stroke="{c}" stroke-width="2.5"/>')
        o.append(f'<rect x="{x0}" y="{y - 11}" width="{tw}" height="22" rx="11" fill="#fff" stroke="{c}" stroke-width="2"{dashed}/>')
        label = {"none on rig": "no lead", "none": "no lead"}.get(nano, nano)
        o.append(f'<text x="{x0 + tw / 2}" y="{y + 4.5}" text-anchor="middle" font-size="12.5" font-weight="600" fill="{c}">{esc(label)}</text>')
        fx = x0 - 12 if left else x0 + tw + 12
        o.append(f'<text x="{fx}" y="{y + 4.5}" text-anchor="{"end" if left else "start"}" font-size="13" fill="#141413">{esc(func)}</text>')
    o.append("</svg>")
    return "".join(o)


def fig_stack():
    """Side view: how the jumper leads reach the socket."""
    o = ['<svg viewBox="0 0 980 250" role="img" aria-label="Adapter socket stack, side view">']
    o.append('<rect x="40" y="196" width="520" height="16" fill="#b08d57"/><text x="50" y="234" font-size="13" fill="#595854">fridge main board</text>')
    o.append('<rect x="150" y="170" width="300" height="26" rx="3" fill="#141413"/><text x="462" y="188" font-size="13">U1 socket (stays on the board)</text>')
    o.append('<rect x="150" y="132" width="300" height="24" rx="3" fill="#46443f"/><text x="462" y="149" font-size="13">adapter socket PI6510 (sacrificial)</text>')
    for i in range(14):
        x = 164 + i * 21
        o.append(f'<rect x="{x}" y="156" width="4" height="16" fill="#8a877f"/>')
        col = list(COL.values())[i % 6]
        o.append(f'<rect x="{x - 1}" y="112" width="6" height="22" fill="#8a877f"/>')
        o.append(f'<rect x="{x - 4}" y="84" width="12" height="30" rx="2" fill="#0c0c0b"/>')
        o.append(f'<path d="M{x + 2},84 C{x + 2},{40 - i * 2} {600},{60 + i * 3} {690},{70 + i * 5}" fill="none" stroke="{col}" stroke-width="3"/>')
    o.append('<rect x="690" y="52" width="250" height="110" rx="6" fill="#ffffff" stroke="#8a877f"/>')
    o.append('<text x="815" y="100" text-anchor="middle" font-size="15" font-weight="600">breadboard</text>')
    o.append('<text x="815" y="122" text-anchor="middle" font-size="13" fill="#595854">old chip sits here</text>')
    o.append('<text x="300" y="30" text-anchor="middle" font-size="13" fill="#595854">28 plug-to-plug jumper leads, one per pin</text>')
    o.append("</svg>")
    return "".join(o)


def _box(x, y, w, h, title, sub="", fill="#ffffff", stroke="#8a877f", tcol="#0c0c0b", bold=True):
    t = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="0" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>'
    ty = y + h / 2 + (5 if not sub else -3)
    t += f'<text x="{x + w / 2}" y="{ty}" text-anchor="middle" font-size="14" font-weight="{700 if bold else 500}" fill="{tcol}">{esc(title)}</text>'
    if sub:
        t += f'<text x="{x + w / 2}" y="{ty + 17}" text-anchor="middle" font-size="11.5" fill="#595854">{esc(sub)}</text>'
    return t


def _wire(x1, y1, x2, y2, col="#595854", dash=False, arrow=""):
    d = ' stroke-dasharray="6 4"' if dash else ""
    m = ""
    if arrow in ("end", "both"):
        m += ' marker-end="url(#ah)"'
    if arrow in ("start", "both"):
        m += ' marker-start="url(#ah)"'
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="2.2"{d}{m}/>'


ARROW = ('<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
         '<path d="M0,0 L10,5 L0,10 z" fill="context-stroke"/></marker></defs>')


def fig_system():
    """What stays and what is replaced."""
    o = ['<svg viewBox="0 0 980 372" role="img" aria-label="System overview">', ARROW]
    o.append(_box(40, 14, 330, 62, "Display and touch board", "4 digits, RUN LED, 4 touch pads"))
    o.append('<rect x="40" y="130" width="610" height="228" rx="0" fill="#fff" stroke="#8a877f" stroke-width="1.5"/>')
    o.append('<text x="56" y="152" font-size="12.5" fill="#595854" font-weight="600">MAIN BOARD (stays as it is)</text>')
    o.append(_box(60, 170, 160, 46, "Segment driver", "8 lines"))
    o.append(_box(60, 232, 160, 46, "Digit and key lines", "5 lines"))
    o.append(_box(60, 294, 160, 46, "5 V regulator"))
    o.append(_box(268, 186, 170, 130, "U1 socket", "old chip out, Nano in", fill="#f8f1e1", stroke="#c27a00", tcol="#7a4d00"))
    o.append(_box(486, 164, 148, 38, "Fan driver", bold=False))
    o.append(_box(486, 210, 148, 38, "Relay driver Q1", bold=False))
    o.append(_box(486, 256, 148, 38, "Buzzer driver Q4", bold=False))
    o.append(_box(486, 302, 148, 38, "Sensor inputs", bold=False))
    o.append(_box(710, 164, 230, 38, "12 V fans", bold=False))
    o.append(_box(710, 210, 230, 38, "Power board, compressor", bold=False, fill="#fdf0f5", stroke="#cc2a68"))
    o.append('<text x="825" y="262" text-anchor="middle" font-size="11" fill="#cc2a68" font-weight="600">240 V: cover stays on</text>')
    o.append(_box(710, 302, 230, 38, "3 temperature sensors", bold=False))
    o.append(_wire(140, 170, 140, 78, COL["seg"], arrow="end"))
    o.append(_wire(190, 232, 190, 78, COL["dig"], arrow="both"))
    o.append('<text x="204" y="108" font-size="11.5" fill="#595854">ribbons X1 and X14</text>')
    o.append(_wire(268, 206, 222, 196, COL["seg"], arrow="end"))
    o.append(_wire(268, 256, 222, 256, COL["dig"], arrow="both"))
    o.append(_wire(222, 312, 268, 300, COL["pwr"], arrow="end"))
    o.append(_wire(438, 206, 486, 184, COL["load"], arrow="end"))
    o.append(_wire(438, 236, 486, 230, COL["load"], arrow="end"))
    o.append(_wire(438, 266, 486, 274, COL["buz"], arrow="end"))
    o.append(_wire(486, 320, 438, 296, COL["ntc"], arrow="end"))
    o.append(_wire(634, 183, 710, 183, COL["load"], arrow="end"))
    o.append(_wire(634, 229, 710, 229, COL["load"], arrow="end"))
    o.append(_wire(710, 321, 634, 321, COL["ntc"], arrow="end"))
    o.append("</svg>")
    return "".join(o)


def fig_chain():
    """The rig and the finished build as chains of parts; bought parts are tinted."""
    new = dict(fill="#f8f1e1", stroke="#c27a00", tcol="#7a4d00")
    o = ['<svg viewBox="0 0 980 232" role="img" aria-label="Rig and finished build, part by part">', ARROW]
    y = 34
    o.append('<text x="20" y="18" font-size="12.5" font-weight="700">On the rig (stages 2 to 4): nothing soldered</text>')
    o.append(_box(20, y, 120, 52, "U1 socket", "on the board"))
    o.append(_box(170, y, 130, 52, "PI6510", "takes the jumper pins", **new))
    o.append(_box(400, y, 190, 52, "PB8817 breadboard", "old chip sits here", **new))
    o.append(_box(820, y, 140, 52, "NANO", fill="#0b5394", stroke="#0b5394", tcol="#fff"))
    o.append(_wire(140, y + 26, 170, y + 26, "#595854"))
    o.append(_wire(300, y + 26, 400, y + 26, "#c27a00", arrow="both"))
    o.append(_wire(590, y + 26, 820, y + 26, "#c27a00", arrow="both"))
    o.append(f'<text x="350" y="{y + 16}" text-anchor="middle" font-size="11" fill="#7a4d00">28 leads</text>')
    o.append(f'<text x="705" y="{y + 16}" text-anchor="middle" font-size="11" fill="#7a4d00">20 plug-socket leads (WC6027)</text>')
    y = 150
    o.append('<text x="20" y="134" font-size="12.5" font-weight="700">Finished (stage 5): one soldered plug</text>')
    o.append(_box(20, y, 120, 52, "U1 socket", "on the board"))
    o.append(_box(170, y, 130, 52, "PI6510", "riser, stays in", **new))
    o.append(_box(330, y, 170, 52, "2 x PI6454", "the plug", **new))
    o.append(_box(820, y, 140, 52, "NANO", fill="#0b5394", stroke="#0b5394", tcol="#fff"))
    o.append(_wire(140, y + 26, 170, y + 26, "#595854"))
    o.append(_wire(300, y + 26, 330, y + 26, "#595854"))
    o.append(_wire(500, y + 26, 820, y + 26, "#c27a00", arrow="both"))
    o.append(f'<text x="660" y="{y + 16}" text-anchor="middle" font-size="11" fill="#7a4d00">the same leads, now soldered into the plug</text>')
    o.append('<rect x="20" y="216" width="14" height="12" fill="#f8f1e1" stroke="#c27a00"/><text x="42" y="226" font-size="11" fill="#595854">bought for this build</text>')
    o.append("</svg>")
    return "".join(o)


def fig_modes():
    """Stage 3 versus stage 4 on the same rig."""
    o = ['<svg viewBox="0 0 980 250" role="img" aria-label="Rig in stage 3 and stage 4">', ARROW]
    for k, (title, chip, chipsub, note, drive) in enumerate([
            ("Stage 3: the old chip runs, the Nano listens", "old chip", "in control", "20 links, inputs only", False),
            ("Stage 4: the old chip is out, the Nano drives", "empty", "chip removed", "same 20 links, now outputs", True)]):
        x = 20 + k * 490
        o.append(f'<rect x="{x}" y="6" width="460" height="238" rx="0" fill="#fff" stroke="#cbc7be"/>')
        o.append(f'<text x="{x + 16}" y="30" font-size="13.5" font-weight="700">{title}</text>')
        o.append(_box(x + 16, 52, 120, 56, "Fridge", "U1 socket"))
        o.append(f'<rect x="{x + 196}" y="46" width="248" height="68" rx="7" fill="#ffffff" stroke="#8a877f" stroke-width="1.5"/>')
        o.append(f'<text x="{x + 206}" y="62" font-size="10.5" fill="#595854">breadboard</text>')
        if drive:
            o.append(f'<rect x="{x + 250}" y="68" width="140" height="36" rx="5" fill="none" stroke="#8a877f" stroke-dasharray="5 4" stroke-width="1.5"/>')
            o.append(f'<text x="{x + 320}" y="91" text-anchor="middle" font-size="12.5" fill="#8a877f">{chip}: {chipsub}</text>')
        else:
            o.append(f'<rect x="{x + 250}" y="68" width="140" height="36" rx="5" fill="#141413"/>')
            o.append(f'<text x="{x + 320}" y="91" text-anchor="middle" font-size="12.5" fill="#fff" font-weight="600">{chip}: {chipsub}</text>')
        o.append(_wire(x + 136, 80, x + 196, 80, "#595854", arrow="both"))
        o.append(f'<text x="{x + 166}" y="70" text-anchor="middle" font-size="10.5" fill="#595854">28 leads</text>')
        o.append(_box(x + 250, 168, 140, 50, "NANO", fill="#0b5394", stroke="#0b5394", tcol="#fff"))
        for i in range(5):
            xx = x + 276 + i * 22
            if drive:
                o.append(_wire(xx, 168, xx, 116, "#c27a00", arrow="end"))
            else:
                o.append(_wire(xx, 114, xx, 166, "#1f6feb", dash=True, arrow="end"))
        o.append(f'<text x="{x + 398}" y="146" font-size="11.5" fill="#595854" text-anchor="start"></text>')
        o.append(f'<text x="{x + 262}" y="146" text-anchor="end" font-size="11.5" fill="#595854">{note}</text>')
        o.append(_box(x + 16, 168, 150, 50, "Laptop", "on battery"))
        o.append(_wire(x + 166, 193, x + 250, 193, "#595854", arrow="both"))
        o.append(f'<text x="{x + 208}" y="184" text-anchor="middle" font-size="10.5" fill="#595854">USB</text>')
    o.append("</svg>")
    return "".join(o)


NANO_L = ["D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "5V", "RST", "GND", "VIN"]
NANO_R = ["D12", "D11", "D10", "D9", "D8", "D7", "D6", "D5", "D4", "D3", "D2", "GND", "RST", "RX0", "TX1"]
# Nano pin -> socket pin whose lead lands there (bank 1). The GND used is the one next to D2.
NANO_FROM = {PINS[n][2]: n for n in (1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20)}


def fig_nano():
    """Nano from the labelled side and from the pin side, with the lead each pin takes."""
    W, H, rh, top = 980, 500, 26, 90
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Nano pinout, both sides">']
    for k, (title, sub, mirror) in enumerate([("From the labelled side", "header pins point away from you", False),
                                              ("From the pin side", "Nano on its back, pins up: how it sits on the rig", True)]):
        cx, bw = 245 + k * 490, 116
        o.append(f'<text x="{cx}" y="22" text-anchor="middle" font-size="14" font-weight="700">{title}</text>')
        o.append(f'<text x="{cx}" y="40" text-anchor="middle" font-size="11.5" fill="#595854">{sub}</text>')
        o.append(f'<rect x="{cx - bw / 2}" y="{top - 24}" width="{bw}" height="{15 * rh + 18}" rx="8" fill="{"#0b5394" if not mirror else "#12406b"}"/>')
        o.append(f'<rect x="{cx - 24}" y="{top - 40}" width="48" height="30" rx="4" fill="#bdb9b0" stroke="#595854"/>')
        o.append(f'<text x="{cx}" y="{top - 20}" text-anchor="middle" font-size="11" fill="#141413">USB</text>')
        left, right = (NANO_R, NANO_L) if mirror else (NANO_L, NANO_R)
        for side, names in ((-1, left), (1, right)):
            gnd_used = False
            for i, name in enumerate(names):
                y = top + i * rh
                px = cx + side * (bw / 2 - 12)
                o.append(f'<circle cx="{px}" cy="{y}" r="6" fill="#d4a017"/>')
                o.append(f'<text x="{px - side * 13}" y="{y + 4}" text-anchor="{"start" if side < 0 else "end"}" font-size="11.5" font-weight="600" fill="#fff">{name}</text>')
                sock = NANO_FROM.get(name)
                label, col, dash = None, "#8a877f", False
                if sock:
                    label, col = f"socket pin {sock}", COL[PINS[sock][1]]
                elif name == "GND" and names is NANO_R:
                    label, col = "socket pin 24", COL["gnd"]
                elif name == "5V":
                    label, col, dash = "pin 5, stage 5 only", COL["pwr"], True
                if label:
                    tw = 128
                    tx = cx + side * (bw / 2 + 16)
                    x0 = tx - tw if side < 0 else tx
                    da = ' stroke-dasharray="4 3"' if dash else ""
                    o.append(f'<line x1="{px + side * 6}" y1="{y}" x2="{tx}" y2="{y}" stroke="{col}" stroke-width="2.4"/>')
                    o.append(f'<rect x="{x0}" y="{y - 11}" width="{tw}" height="22" rx="11" fill="#fff" stroke="{col}" stroke-width="2"{da}/>')
                    o.append(f'<text x="{x0 + tw / 2}" y="{y + 4.3}" text-anchor="middle" font-size="12" font-weight="600" fill="{col}">{label}</text>')
    o.append(f'<text x="{W / 2}" y="{H - 8}" text-anchor="middle" font-size="12" fill="#595854">D2 to D5 take socket pins 1 to 4 in bank 1 and 25 to 28 in bank 2. Pins with no tag stay empty.</text>')
    o.append("</svg>")
    return "".join(o)


def fig_breadboard():
    """Mini breadboard: the old chip, the 28 harness leads and the 20 links."""
    P, X0, cols = 44, 170, 17
    ry = {r: 92 + i * 27 for i, r in enumerate("abcde")}
    ry.update({r: 92 + 7 * 27 + i * 27 for i, r in enumerate("fghij")})
    x = lambda c: X0 + (c - 1) * P
    W, H = 980, 478
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Mini breadboard layout">']
    o.append(f'<rect x="{X0 - 30}" y="{ry["a"] - 24}" width="{(cols - 1) * P + 60}" height="{ry["j"] - ry["a"] + 48}" rx="8" fill="#ffffff" stroke="#8a877f" stroke-width="1.5"/>')
    o.append(f'<rect x="{X0 - 30}" y="{ry["e"] + 13}" width="{(cols - 1) * P + 60}" height="{ry["f"] - ry["e"] - 26}" fill="#e3e2de"/>')
    for c in range(1, cols + 1):
        for r in "abcdefghij":
            o.append(f'<circle cx="{x(c)}" cy="{ry[r]}" r="3.2" fill="#bdb9b0"/>')
    for r in "abcdefghij":
        o.append(f'<text x="{X0 - 44}" y="{ry[r] + 4}" font-size="11" text-anchor="middle" fill="#8a877f">{r}</text>')
    U0 = 2
    ucol = lambda n: U0 + (n - 1) if n <= 14 else U0 + (28 - n)
    o.append(f'<rect x="{x(U0) - 16}" y="{ry["e"] + 6}" width="{13 * P + 32}" height="{ry["f"] - ry["e"] - 12}" rx="4" fill="#141413"/>')
    o.append(f'<circle cx="{x(U0) - 16}" cy="{(ry["e"] + ry["f"]) / 2}" r="8" fill="#ffffff"/>')
    o.append(f'<text x="{x(U0 + 6.5)}" y="{(ry["e"] + ry["f"]) / 2 + 5}" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">old chip (lift out for stage 4)</text>')
    for n in range(1, 29):
        low = n <= 14
        cx = x(ucol(n))
        func, grp, nano, _ = PINS[n]
        c = COL[grp]
        o.append(f'<rect x="{cx - 5}" y="{ry["f" if low else "e"] - 5}" width="10" height="10" fill="#8a877f"/>')
        o.append(f'<text x="{cx}" y="{ry["f"] - 13 if low else ry["e"] + 22}" text-anchor="middle" fill="#cbc7be" font-size="11">{n}</text>')
        hr, lr = ("g", "h") if low else ("d", "c")
        o.append(f'<circle cx="{cx}" cy="{ry[hr]}" r="11.5" fill="{c}"/>')
        o.append(f'<text x="{cx}" y="{ry[hr] + 4.3}" text-anchor="middle" fill="#fff" font-size="12.5" font-weight="700">{n}</text>')
        if not nano.startswith("none"):
            bank2 = "bank 2" in nano
            name = nano.split(" ")[0]
            da = ' stroke-dasharray="3 3"' if bank2 else ""
            o.append(f'<circle cx="{cx}" cy="{ry[lr]}" r="9.5" fill="#fff" stroke="{c}" stroke-width="3"{da}/>')
            ly = ry["j"] + 46 if low else ry["a"] - 36
            o.append(f'<line x1="{cx}" y1="{ry[lr] + (10 if low else -10)}" x2="{cx}" y2="{ly + (-14 if low else 6)}" stroke="{c}" stroke-width="2.4"{da}/>')
            o.append(f'<text x="{cx}" y="{ly}" text-anchor="middle" font-size="12.5" font-weight="700" fill="{c}">{name}</text>')
    o.append(f'<text x="{W / 2}" y="24" text-anchor="middle" font-size="12" fill="#595854">Nano pin each link goes to (dashed: bank 2, fitted in the second pass)</text>')
    o.append(f'<circle cx="{X0 - 12}" cy="{H - 16}" r="9" fill="#595854"/><text x="{X0 + 4}" y="{H - 12}" font-size="12" fill="#46443f">plug-to-plug lead from that adapter socket hole</text>')
    o.append(f'<circle cx="{X0 + 330}" cy="{H - 16}" r="8" fill="#fff" stroke="#595854" stroke-width="3"/><text x="{X0 + 346}" y="{H - 12}" font-size="12" fill="#46443f">plug end of a plug-to-socket link to the Nano</text>')
    o.append("</svg>")
    return "".join(o)


SEG_SHAPES = {  # x, y, w, h in a 60 x 100 cell
    "a": (12, 0, 36, 9), "b": (49, 10, 9, 36), "c": (49, 56, 9, 36), "d": (12, 93, 36, 9),
    "e": (2, 56, 9, 36), "f": (2, 10, 9, 36), "g": (12, 46, 36, 9),
}
DIGIT_SEGS = {"0": "abcdef", "1": "bc", "2": "abdeg", "3": "abcdg", "6": "acdefg", "8": "abcdefg", " ": ""}


def _digit(x, y, k, lit, on="#e5484d", labels=False):
    t = ""
    for name, (sx, sy, sw, sh) in SEG_SHAPES.items():
        col = on if name in lit else "#e3e2de"
        t += f'<rect x="{x + sx * k}" y="{y + sy * k}" width="{sw * k}" height="{sh * k}" rx="{3 * k}" fill="{col}"/>'
        if labels:
            t += f'<text x="{x + (sx + sw / 2) * k}" y="{y + (sy + sh / 2) * k + 5}" text-anchor="middle" font-size="13" font-weight="700" fill="#fff">{name}</text>'
    return t


def fig_segments():
    """Segment names, the display layout, and how a scan row reads."""
    o = ['<svg viewBox="0 0 980 230" role="img" aria-label="Segment names and display layout">']
    o.append('<text x="30" y="20" font-size="13.5" font-weight="700">Segment names</text>')
    o.append(_digit(46, 40, 1.6, "abcdefg", on="#c27a00", labels=True))
    o.append('<circle cx="160" cy="196" r="9" fill="#c27a00"/><text x="176" y="201" font-size="12" fill="#595854">dp</text>')
    o.append('<text x="270" y="20" font-size="13.5" font-weight="700">The display: one digit lit at a time</text>')
    for i, (ch, lab) in enumerate(zip("1203", ("digit 1", "digit 2", "digit 3", "digit 4"))):
        dx = 280 + i * 78 + (26 if i > 1 else 0)
        o.append(_digit(dx, 44, 0.95, DIGIT_SEGS[ch]))
        o.append(f'<text x="{dx + 28}" y="162" text-anchor="middle" font-size="11" fill="#595854">{lab}</text>')
    o.append('<text x="347" y="186" text-anchor="middle" font-size="12" font-weight="600">REL: cabinet</text>')
    o.append('<text x="529" y="186" text-anchor="middle" font-size="12" font-weight="600">SET: setpoint</text>')
    o.append('<text x="650" y="20" font-size="13.5" font-weight="700">Reading a row of the t output</text>')
    rows = [("digit 1 line + b c", "1"), ("digit 2 line + a b d e g", "2"), ("digit 3 line + a b c d e f", "0"), ("digit 4 line + a b c d g", "3")]
    for i, (txt, ch) in enumerate(rows):
        y = 52 + i * 40
        o.append(f'<text x="650" y="{y + 16}" font-size="12.5" fill="#141413" font-family="JetBrains Mono, Menlo, monospace">{txt}</text>')
        o.append(_digit(912, y - 6, 0.34, DIGIT_SEGS[ch]))
    o.append('<text x="650" y="216" font-size="11.5" fill="#595854">What the display showed turns pins into segment names.</text>')
    o.append("</svg>")
    return "".join(o)


def fig_thermostat():
    """Illustrative thermostat cycle."""
    o = ['<svg viewBox="0 0 980 270" role="img" aria-label="Thermostat cycle">']
    x0, x1, yT = 90, 950, lambda t: 204 - t * 23   # deg C -> y
    for t, lab, dash in ((4, "cut in: set + 1", True), (3, "setpoint 3 °C", False), (2, "cut out: set − 1", True)):
        da = ' stroke-dasharray="6 5"' if dash else ""
        o.append(f'<line x1="{x0}" y1="{yT(t)}" x2="{x1}" y2="{yT(t)}" stroke="#8a877f" stroke-width="1.2"{da}/>')
        o.append(f'<text x="{x0 - 8}" y="{yT(t) + 4}" text-anchor="end" font-size="11" fill="#595854">{t}°</text>')
        o.append(f'<text x="{x0 + 8}" y="{yT(t) - 5}" font-size="11" fill="#595854">{lab}</text>')
    pts = [(90, 7.6), (190, 7.8), (430, 2), (590, 4), (690, 2), (850, 4), (950, 2.2)]
    o.append('<polyline fill="none" stroke="#0e8a8a" stroke-width="3" stroke-linejoin="round" points="' +
             " ".join(f"{px},{yT(t)}" for px, t in pts) + '"/>')
    o.append(f'<text x="200" y="{yT(7.8) + 4}" font-size="11.5" fill="#0e8a8a" font-weight="600">cabinet temperature</text>')
    yb = 222
    o.append(f'<text x="{x0 - 8}" y="{yb + 15}" text-anchor="end" font-size="11" fill="#595854">compressor</text>')
    for a, b, on, lab in ((90, 190, False, "3 min start delay"), (190, 430, True, "ON"), (430, 590, False, "rest, 5 min minimum"),
                          (590, 690, True, "ON"), (690, 850, False, "rest"), (850, 950, True, "ON")):
        o.append(f'<rect x="{a}" y="{yb}" width="{b - a}" height="22" fill="{"#c2338b" if on else "#e3e2de"}" stroke="#fff"/>')
        o.append(f'<text x="{(a + b) / 2}" y="{yb + 15}" text-anchor="middle" font-size="11" font-weight="600" fill="{"#fff" if on else "#595854"}">{lab}</text>')
        o.append(f'<line x1="{a}" y1="16" x2="{a}" y2="{yb}" stroke="#cbc7be" stroke-width="1"/>')
    o.append(f'<text x="{x1}" y="262" text-anchor="end" font-size="11" fill="#595854">time (not to scale)</text>')
    o.append("</svg>")
    return "".join(o)


def fig_cup():
    """Cross-section: a wire soldered into a machined socket cup."""
    o = ['<svg viewBox="0 0 330 250" role="img" aria-label="Solder cup cross-section">']
    o.append('<rect x="40" y="120" width="250" height="50" rx="4" fill="#46443f"/>')
    for i, cx in enumerate((95, 165, 235)):
        o.append(f'<path d="M{cx - 13},114 L{cx + 13},114 L{cx + 9},168 L{cx + 3},172 L{cx + 3},226 L{cx - 3},226 L{cx - 3},172 L{cx - 9},168 z" fill="#d4a017"/>')
        o.append(f'<path d="M{cx - 8},118 L{cx + 8},118 L{cx + 5},158 L{cx - 5},158 z" fill="{"#bdb9b0" if i < 2 else "#141413"}"/>')
    for cx, col in ((95, COL["seg"]), (165, COL["dig"])):
        o.append(f'<rect x="{cx - 2}" y="92" width="4" height="56" fill="#b87333"/>')
        o.append(f'<rect x="{cx - 6}" y="34" width="12" height="62" rx="5" fill="{col}"/>')
        o.append(f'<path d="M{cx - 9},118 q9,-12 18,0 z" fill="#bdb9b0"/>')
    o.append('<text x="254" y="100" font-size="11" fill="#595854">empty cup</text>')
    o.append('<text x="130" y="18" text-anchor="middle" font-size="11" fill="#595854">insulation stops just above the joint</text>')
    o.append('<text x="165" y="244" text-anchor="middle" font-size="11" fill="#595854">round legs plug into the U1 socket</text>')
    o.append("</svg>")
    return "".join(o)



def fig_plug():
    """Final plug: two 14-pin machined sockets end to end, a wire soldered into each cup."""
    W, H = 980, 434
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Final plug and assembly">']
    # top view
    P, X0, yt, yb = 30, 70, 78, 152
    o.append('<text x="40" y="26" font-size="14" font-weight="700">Plug, seen from above (wire side)</text>')
    for k in range(2):
        o.append(f'<rect x="{X0 - 16 + k * 7 * P}" y="{yt - 18}" width="{7 * P - 4}" height="{yb - yt + 36}" rx="5" fill="#141413"/>')
    o.append(f'<circle cx="{X0 - 16}" cy="{(yt + yb) / 2}" r="8" fill="#fff"/>')
    o.append(f'<text x="{X0 + 3.5 * P - 18}" y="{(yt + yb) / 2 + 5}" text-anchor="middle" fill="#cbc7be" font-size="12">PI6454</text>')
    o.append(f'<text x="{X0 + 10.5 * P - 18}" y="{(yt + yb) / 2 + 5}" text-anchor="middle" fill="#cbc7be" font-size="12">PI6454</text>')
    for n in range(1, 29):
        cx = X0 + (n - 1) * P if n <= 14 else X0 + (28 - n) * P
        cy = yb if n <= 14 else yt
        func, grp, nano, _ = PINS[n]
        c = COL[grp]
        wired = n == 5 or not nano.startswith("none")
        o.append(f'<circle cx="{cx}" cy="{cy}" r="10" fill="{"#d4a017" if wired else "#595854"}" stroke="#fff" stroke-width="1.5"/>')
        o.append(f'<text x="{cx}" y="{cy + 3.8}" text-anchor="middle" font-size="10.5" font-weight="700" fill="#0c0c0b">{n}</text>')
        if wired or n == 5:
            ye = cy + (34 if n <= 14 else -34)
            o.append(f'<line x1="{cx}" y1="{cy + (11 if n <= 14 else -11)}" x2="{cx}" y2="{ye}" stroke="{c}" stroke-width="4" stroke-linecap="round"/>')
    o.append(f'<text x="{X0 + 14 * P + 14}" y="{yt + 4}" font-size="12.5" fill="#595854">row of pins 28 … 15</text>')
    o.append(f'<text x="{X0 + 14 * P + 14}" y="{yb + 4}" font-size="12.5" fill="#595854">row of pins 1 … 14 (pin 1 at the notch end)</text>')
    o.append(f'<text x="{X0 + 14 * P + 14}" y="{(yt + yb) / 2 + 4}" font-size="12.5" fill="#595854">grey cups (21, 22, 23): no wire</text>')
    # side view
    y0 = 240
    o.append(f'<text x="40" y="{y0 - 14}" font-size="14" font-weight="700">Installed, side view</text>')
    o.append(f'<rect x="40" y="{y0 + 148}" width="470" height="14" fill="#b08d57"/><text x="46" y="{y0 + 182}" font-size="12.5" fill="#595854">fridge main board</text>')
    o.append(f'<rect x="110" y="{y0 + 124}" width="300" height="24" rx="3" fill="#141413"/><text x="420" y="{y0 + 141}" font-size="12.5">U1 socket</text>')
    o.append(f'<rect x="110" y="{y0 + 94}" width="300" height="20" rx="3" fill="#8a877f"/><text x="420" y="{y0 + 109}" font-size="12.5">riser PI6510</text>')
    o.append(f'<rect x="110" y="{y0 + 58}" width="300" height="22" rx="3" fill="#46443f"/><text x="420" y="{y0 + 74}" font-size="12.5">machined sockets (the plug)</text>')
    o.append(f'<path d="M104,{y0 + 60} q156,-52 312,0 z" fill="#e8d9a8" stroke="#b8a15a"/><text x="96" y="{y0 + 52}" font-size="12.5" text-anchor="end">hot glue</text>')
    for i in range(14):
        xx = 124 + i * 21
        o.append(f'<rect x="{xx}" y="{y0 + 80}" width="3.5" height="16" fill="#d4a017"/>')
        o.append(f'<rect x="{xx}" y="{y0 + 114}" width="3.5" height="12" fill="#bdb9b0"/>')
        col = COL[PINS[i + 1][1]]
        o.append(f'<path d="M{xx + 2},{y0 + 50} C{xx + 2},{y0 - 20 + i} 560,{y0 + 30 + i * 2} 660,{y0 + 46 + i * 3}" fill="none" stroke="{col}" stroke-width="2.6"/>')
    o.append(f'<rect x="660" y="{y0 + 28}" width="250" height="76" rx="10" fill="#0b5394" opacity="0.92"/>')
    o.append(f'<rect x="652" y="{y0 + 22}" width="266" height="88" rx="14" fill="none" stroke="#8a877f" stroke-dasharray="6 4"/>')
    o.append(f'<rect x="908" y="{y0 + 50}" width="30" height="32" rx="3" fill="#bdb9b0" stroke="#595854"/>')
    o.append(f'<text x="785" y="{y0 + 72}" text-anchor="middle" fill="#fff" font-size="16" font-weight="700">NANO</text>')
    o.append(f'<text x="785" y="{y0 + 130}" text-anchor="middle" font-size="12.5" fill="#595854">wrapped in tape, USB end left open</text>')
    o.append(f'<text x="560" y="{y0 + 4}" text-anchor="middle" font-size="12.5" fill="#595854">150 mm leads, socket ends on the Nano pins</text>')
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- tables
def parts_table(rows):
    out = ['<table class="parts"><thead><tr><th>Part</th><th>Purpose</th><th class="n">Qty</th><th class="n">Total</th><th>Jaycar</th></tr></thead><tbody>']
    tot = 0
    for name, cat, slug, price, qty, why in rows:
        tot += price * qty
        url = f"{J}{slug}/p/{cat}" if slug else f"{J}p/{cat}"
        out.append(f'<tr><td><b>{esc(name)}</b></td><td class="why">{esc(why)}</td><td class="n">{qty}</td>'
                   f'<td class="n">${price * qty:.2f}</td><td><a href="{url}">{cat}</a></td></tr>')
    out.append(f'<tr class="tot"><td colspan="3">Total</td><td class="n">${tot:.2f}</td><td></td></tr></tbody></table>')
    return "".join(out), tot


def harness_table():
    out = ['<table class="pins"><thead><tr><th class="n">Socket pin</th><th>Nano pin</th><th>Expected to be</th><th>Trace confidence</th></tr></thead><tbody>']
    order = [1, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 24, 25, 26, 27, 28, 5, 21, 22, 23]
    for n in order:
        func, grp, nano, conf = PINS[n]
        lead = {"none on rig": "no link (old chip only)", "none": "no link (old chip only)"}.get(nano, nano)
        out.append(f'<tr><td class="n"><span class="dot" style="background:{COL[grp]}"></span>{n}</td><td><b>{esc(lead)}</b></td><td>{esc(func)}</td><td class="why">{esc(conf)}</td></tr>')
    out.append("</tbody></table>")
    return "".join(out)


def legend():
    keys = ["seg", "dig", "load", "buz", "ntc", "pwr", "gnd", "open"]
    return '<p class="legend">' + "".join(
        f'<span><i style="background:{COL[k]}"></i>{GROUP_NAME[k]}</span>' for k in keys) + "</p>"


CSS = """
/* drksci theme (from drksci-fumadocs src/tokens/themes/drksci.ts): warm paper, near-black ink,
   Inter text with heavy tight titles, small spaced JetBrains Mono for labels, tables and data,
   flat corners, plotter pens as the only accent colour. Wire and component colours are the guide's own. */
@font-face { font-family: "Inter"; src: url("fonts/inter.woff2") format("woff2"); font-weight: 100 900; }
@font-face { font-family: "JetBrains Mono"; src: url("fonts/jetbrains-mono.woff2") format("woff2"); font-weight: 100 800; }
:root {
  --paper: #fbfaf7; --ink: #0c0c0b; --mute: #46443f; --faint: #595854; --line: #cbc7be; --sunken: #f1f0ec; --card: #ffffff;
  --pen-pink: #ff2e7e; --pen-blue: #2d5bff; --pen-teal: #009488; --pen-amber: #c27a00; --pen-violet: #7b3cff;
  --sans: "Inter", system-ui, -apple-system, "Helvetica Neue", sans-serif;
  --mono: "JetBrains Mono", ui-monospace, "SFMono-Regular", Menlo, monospace;
}
@page { size: A4; margin: 0; }
* { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
html { font: 10.2pt/1.56 var(--sans); color: var(--ink); background: var(--paper); }
body { margin: 0; }
svg { width: 100%; height: auto; display: block; font-family: var(--sans); }
h1 { font-size: 35pt; line-height: 1.02; margin: 0 0 6mm; font-weight: 800; letter-spacing: -0.035em; }
h2 { font-size: 21pt; line-height: 1.05; margin: 0 0 4mm; font-weight: 800; letter-spacing: -0.03em; }
h2 .num { display: inline-block; min-width: 9mm; height: 9mm; line-height: 9mm; text-align: center;
  background: var(--ink); color: var(--paper); font: 500 11pt/9mm var(--mono); letter-spacing: 0; margin-right: 3.5mm; vertical-align: 1.2mm; }
h3 { font: 500 7.6pt/1.4 var(--mono); letter-spacing: 0.12em; text-transform: uppercase; color: var(--mute);
  margin: 6mm 0 2mm; padding-top: 2mm; border-top: 0.25mm solid var(--line); }
p { margin: 0 0 2.5mm; }
section { break-before: page; padding: 15mm 15mm 0; }
section.first { break-before: auto; }
.lede { font-size: 13pt; line-height: 1.4; color: var(--mute); max-width: 150mm; }
.kicker, .time { font: 500 7.6pt/1.4 var(--mono); letter-spacing: 0.12em; text-transform: uppercase; color: var(--mute); }
.kicker { margin-bottom: 5mm; }
.time { margin: -1mm 0 5mm; }
ol, ul { margin: 0 0 3mm; padding-left: 5.5mm; }
li { margin-bottom: 1.3mm; }
ol > li::marker { font: 500 8.4pt var(--mono); color: var(--mute); }
code, kbd { font: 8.6pt/1.3 var(--mono); background: var(--sunken); padding: 0.3mm 1.2mm; }
pre { font: 7.9pt/1.5 var(--mono); background: #030620; color: #dcefd3; padding: 3.5mm 4.5mm; margin: 0 0 3mm; white-space: pre; overflow: hidden; }
.warn, .note { border-left: 0.9mm solid var(--pen-pink); background: color-mix(in srgb, var(--pen-pink) 6%, var(--card));
  padding: 2.5mm 4mm; margin: 3mm 0; break-inside: avoid; }
.note { border-color: var(--pen-teal); background: color-mix(in srgb, var(--pen-teal) 7%, var(--card)); }
.warn b:first-child, .note b:first-child { display: block; font: 500 7.6pt/1.6 var(--mono); letter-spacing: 0.12em; text-transform: uppercase; }
.warn b:first-child { color: #cc2a68; }
.note b:first-child { color: #007c84; }
figure { margin: 3mm 0 4mm; break-inside: avoid; }
figure.frame { background: var(--sunken); padding: 3.5mm; }
figure.side { float: right; width: 50mm; margin: 0 0 2mm 5mm; }
figcaption { font-size: 8.6pt; line-height: 1.45; color: var(--faint); margin-top: 2mm; }
table { border-collapse: collapse; width: 100%; font-size: 9.2pt; margin: 2mm 0 4mm; }
th { text-align: left; font: 500 7pt/1.4 var(--mono); letter-spacing: 0.12em; text-transform: uppercase; color: var(--mute);
  border-bottom: 0.35mm solid var(--ink); padding: 1.2mm 2mm; }
td { border-bottom: 0.2mm solid var(--line); padding: 1.2mm 2mm; vertical-align: top; }
td.n, th.n { text-align: right; white-space: nowrap; font-family: var(--mono); font-size: 8.4pt; }
table.pins td.n, table.pins th.n { text-align: left; }
table.pins td { padding: 0.75mm 2mm; }
table.pins td b { font: 500 8.4pt var(--mono); }
table.parts td { padding: 0.9mm 2mm; }
table.parts { margin-bottom: 2.5mm; }
table.parts td a { font: 500 8.4pt var(--mono); }
table.parts td b { font-weight: 600; }
td.why { color: var(--faint); }
tr.tot td { font-weight: 700; border-bottom: none; }
a { color: var(--pen-blue); text-decoration: none; }
.dot { display: inline-block; width: 2.6mm; height: 2.6mm; border-radius: 50%; margin-right: 2mm; vertical-align: -0.2mm; }
.legend { font: 500 7.2pt/1.5 var(--mono); letter-spacing: 0.06em; text-transform: uppercase; color: var(--mute); display: flex; flex-wrap: wrap; gap: 1mm 5mm; margin: 1mm 0 3mm; }
.legend i { display: inline-block; width: 6mm; height: 1.3mm; margin-right: 1.5mm; vertical-align: middle; }
.stages { display: grid; grid-template-columns: repeat(5, 1fr); gap: 0; margin: 2mm 0 5mm; border: 0.25mm solid var(--line); background: var(--card); }
.stages div { padding: 3mm; font-size: 8.8pt; line-height: 1.38; border-right: 0.25mm solid var(--line); }
.stages div:last-child { border-right: none; }
.stages b { display: block; font-size: 10.5pt; font-weight: 800; letter-spacing: -0.02em; margin-bottom: 1mm; }
.stages .n { font: 500 7.6pt/1 var(--mono); letter-spacing: 0.12em; color: var(--mute); display: block; margin-bottom: 2.5mm; }
.stages .n::before { content: "STAGE "; }
.stages .solder { background: color-mix(in srgb, var(--pen-amber) 9%, var(--card)); }
.stages .solder .n { color: var(--pen-amber); }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; }
.callouts { columns: 2; column-gap: 8mm; font-size: 9.3pt; padding-left: 5.5mm; }
.callouts li { break-inside: avoid; }
.cover-meta { color: var(--faint); font-size: 8.8pt; margin-top: 8mm; padding-top: 3mm; border-top: 0.25mm solid var(--line); }
.check { list-style: none; padding-left: 0; }
.check li::before { content: "\\2610"; margin-right: 2mm; font-size: 12pt; vertical-align: -0.3mm; }
.photo { overflow: hidden; }
"""


# ---------------------------------------------------------------- physical view from real footprints
HW = ROOT / "hardware"
NANO_PAD_NAMES = ["TX1", "RX0", "RST", "GND", "D2", "D3", "D4", "D5", "D6", "D7", "D8", "D9", "D10", "D11", "D12",
                  "D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "5V", "RST", "GND", "VIN"]
# Finished plug: socket pin -> Nano pad number in the KiCad footprint (bank 1 map; provisional until the sniff stage).
FINAL_NET = {1: 5, 2: 6, 3: 7, 4: 8, 6: 9, 7: 10, 8: 11, 9: 12, 10: 13, 11: 14, 12: 15,
             13: 19, 14: 20, 16: 21, 17: 22, 18: 23, 19: 24, 15: 25, 20: 26, 5: 27, 24: 29}


def footprint_pads(name):
    """Pad number -> (x, y) in mm, read from a KiCad .kicad_mod file in hardware/footprints/."""
    import re
    text = (HW / "footprints" / name).read_text()
    pads = re.findall(r'\(pad\s+"?(\w+)"?\s+thru_hole\s+\w+\s*\(at\s+([-\d.]+)\s+([-\d.]+)', text)
    return {int(n): (float(x), float(y)) for n, x, y in pads}


def fig_physical():
    """Finished wiring, to scale, drawn from the KiCad Arduino_Nano and DIP-28_W7.62mm_Socket footprints."""
    nano, plug = footprint_pads("Arduino_Nano.kicad_mod"), footprint_pads("DIP-28_W7.62mm_Socket.kicad_mod")
    K, LANE = 11.0, 1.27                       # px per mm, lead spacing in mm
    NX, NY = 0.0, 0.0                          # Nano origin (mm): pin-side view, USB to the right, D row on top
    PX, PY = (35.56 - 33.02) / 2, 15.24 + 18.5 # plug origin: seen from the wire side, pin 1 bottom-left
    npos = {n: (NX + y, NY + x) for n, (x, y) in nano.items()}
    ppos = {n: (PX + y, PY + (7.62 - x)) for n, (x, y) in plug.items()}
    top, right, bottom = NY - 1.27 - 3.0, NX + 41.91 + 4.5, PY + 7.62 + 1.6 + 2.5
    ox, oy = 17.0, -(top - 10 * LANE) + 4.0
    W = (ox + right + 14 * LANE + 5) * K
    H = (oy + bottom + 12 * LANE + 4) * K
    X = lambda mm: round((ox + mm) * K, 1)
    Y = lambda mm: round((oy + mm) * K, 1)
    o = [f'<svg viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-label="Finished wiring, to scale">']
    # boards
    o.append(f'<rect x="{X(NX - 3.81)}" y="{Y(NY - 1.27)}" width="{45.72 * K}" height="{17.78 * K}" fill="#0b5394"/>')
    o.append(f'<rect x="{X(NX + 38.6)}" y="{Y(NY + 3.1)}" width="{7.4 * K}" height="{9.0 * K}" rx="{1.2 * K}" fill="#bdb9b0" stroke="#595854"/>')
    o.append(f'<text x="{X(NX + 42.3)}" y="{Y(NY + 8.1)}" text-anchor="middle" font-size="10" fill="#141413">USB-C</text>')
    for i in range(3):
        for j in range(2):
            o.append(f'<rect x="{X(NX - 2.9 + j * 2.54) - 5}" y="{Y(NY + 5.08 + i * 2.54) - 5}" width="10" height="10" fill="#141413"/>')
    o.append(f'<text x="{X(NX + 17.8)}" y="{Y(NY + 8.1)}" text-anchor="middle" font-size="15" font-weight="700" fill="#fff">NANO, pin side up</text>')
    o.append(f'<rect x="{X(PX - 1.27)}" y="{Y(PY - 1.27)}" width="{35.56 * K}" height="{10.16 * K}" rx="3" fill="#141413"/>')
    o.append(f'<circle cx="{X(PX - 1.27)}" cy="{Y(PY + 3.81)}" r="{1.0 * K}" fill="#f1f0ec"/>')
    o.append(f'<text x="{X(PX + 16.5)}" y="{Y(PY + 4.25)}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#cbc7be">PLUG, wire side up</text>')
    # leads
    def path(pts, col):
        d = "M" + " L".join(f"{X(x)},{Y(y)}" for x, y in pts)
        return f'<path d="{d}" fill="none" stroke="{col}" stroke-width="3.2" stroke-linejoin="round" stroke-linecap="round" opacity="0.92"/>'
    gap0 = NY + 15.24 + 2.6
    gap_lane = {24: 0, 5: 1, 20: 2, 15: 3, 19: 4, 18: 5, 17: 6, 16: 7, 14: 8, 13: 9}
    around = [14, 13, 12, 11, 10, 9, 8, 7, 6, 4, 3, 2, 1]        # innermost first
    for s_pin, n_pad in FINAL_NET.items():
        col = COL[PINS[s_pin][1]]
        (sx, sy), (nx, ny) = ppos[s_pin], npos[n_pad]
        if s_pin >= 15:                                           # plug top row -> Nano A row, across the gap
            gy = gap0 + gap_lane[s_pin] * LANE
            pts = [(sx, sy), (sx, gy), (nx, gy), (nx, ny)]
        elif s_pin == 5:                                          # 5 V passes up between the plug's columns
            gy = gap0 + gap_lane[5] * LANE
            pts = [(sx, sy), (sx - 1.27, sy - 1.6), (sx - 1.27, gy), (nx, gy), (nx, ny)]
        else:
            k = around.index(s_pin)
            by, rx = bottom + k * LANE, right + k * LANE
            if s_pin in (13, 14):                                 # back into the gap from the USB side
                gy = gap0 + gap_lane[s_pin] * LANE
                pts = [(sx, sy), (sx, by), (rx, by), (rx, gy), (nx, gy), (nx, ny)]
            else:                                                 # round the USB end to the D row
                ty = top - (k - 2) * LANE
                pts = [(sx, sy), (sx, by), (rx, by), (rx, ty), (nx, ty), (nx, ny)]
        o.append(path(pts, col))
    # pads and labels on top of the leads
    used_n = set(FINAL_NET.values())
    for n, (x, y) in npos.items():
        on_top = n <= 15
        o.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="{0.8 * K}" fill="{"#d4a017" if n in used_n else "#8a877f"}" stroke="#fff" stroke-width="1"/>')
        o.append(f'<text x="{X(x)}" y="{Y(y + (2.35 if on_top else -1.55))}" text-anchor="middle" font-size="9.4" font-weight="600" fill="#fff">{NANO_PAD_NAMES[n - 1]}</text>')
    for n, (x, y) in ppos.items():
        wired = n in FINAL_NET
        o.append(f'<circle cx="{X(x)}" cy="{Y(y)}" r="{0.95 * K}" fill="{"#d4a017" if wired else "#595854"}" stroke="#fff" stroke-width="1"/>')
        o.append(f'<text x="{X(x)}" y="{Y(y) + 3.6}" text-anchor="middle" font-size="9.6" font-weight="700" fill="#141413">{n}</text>')
    # dimensions
    def dim(x, y1, y2, label):
        return (f'<line x1="{X(x)}" y1="{Y(y1)}" x2="{X(x)}" y2="{Y(y2)}" stroke="#595854" stroke-width="1"/>'
                f'<line x1="{X(x) - 4}" y1="{Y(y1)}" x2="{X(x) + 4}" y2="{Y(y1)}" stroke="#595854"/><line x1="{X(x) - 4}" y1="{Y(y2)}" x2="{X(x) + 4}" y2="{Y(y2)}" stroke="#595854"/>'
                f'<text x="{X(x) - 6}" y="{Y((y1 + y2) / 2) + 4}" text-anchor="end" font-size="10.5" fill="#595854">{label}</text>')
    o.append(dim(NX - 5.6, NY, NY + 15.24, "15.24 mm"))
    o.append(dim(PX - 3.6, PY, PY + 7.62, "7.62 mm"))
    o.append("</svg>")
    return "".join(o)


def kicad_figure(name):
    """A figure drawn by tools/schematic.py or tools/board.py, both of which read hardware/netlist.csv."""
    return (DOCS / "img" / f"{name}.svg").read_text()


def export_netlist():
    """hardware/netlist.csv: one row per socket pin, for the rig and for the finished plug."""
    rows = ["socket_pin,traced_function,confidence,rig_nano_pin,plug_nano_pin"]
    for n in range(1, 29):
        func, _, rig, conf = PINS[n]
        rig = "" if rig.startswith("none") else rig
        final = NANO_PAD_NAMES[FINAL_NET[n] - 1] if n in FINAL_NET else ""
        rows.append(f'{n},{func},{conf},{rig},{final}')
    (HW / "netlist.csv").write_text("\n".join(rows) + "\n")


def export_figures():
    """Write each figure as a standalone SVG in docs/img/ (GitHub renders them from the Markdown pages)."""
    import base64
    img = DOCS / "img"
    img.mkdir(exist_ok=True)
    photo = base64.b64encode((DOCS / "main-board-top.jpg").read_bytes()).decode()
    figs = {"system": fig_system, "finished-build": fig_plug, "parts-chain": fig_chain, "main-board": fig_board,
            "socket-pinout": fig_socket, "nano-pinout": fig_nano, "adapter-stack": fig_stack, "breadboard": fig_breadboard,
            "rig-modes": fig_modes, "physical-wiring": fig_physical, "segments": fig_segments, "thermostat": fig_thermostat, "solder-cup": fig_cup}
    for name, fn in figs.items():
        svg = fn().replace('href="main-board-top.jpg"', f'href="data:image/jpeg;base64,{photo}"')
        head, rest = svg.split(">", 1)
        w, h = head.split('viewBox="0 0 ')[1].split('"')[0].split()
        pad = 0 if name == "main-board" else 18
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-pad} {-pad} {float(w) + 2 * pad} {float(h) + 2 * pad}" '
                f'font-family="Inter, system-ui, -apple-system, Helvetica, Arial, sans-serif"')
        bg = "" if name == "main-board" else f'<rect x="{-pad}" y="{-pad}" width="{float(w) + 2 * pad}" height="{float(h) + 2 * pad}" fill="#f1f0ec"/>'
        (img / f"{name}.svg").write_text(head + ">" + bg + rest)


def build():
    export_netlist()                                             # the schematic and board are drawn from the CSV, so write it first
    for tool in ("brand.py", "schematic.py", "perfboard.py", "board.py"):
        subprocess.run([sys.executable, str(ROOT / "tools" / tool)], check=True)
    parts, _ = parts_table(PARTS)
    body = f"""
<section class="first">
<div class="kicker">beerctl / build guide / NPW46</div>
<h1>Wine cooler to beer fridge,<br>with one Arduino Nano</h1>
<p class="lede">One chip comes out of the Omega / Neil Perry NPW46's main board and a Nano goes in its place, on a plug.
The display, touch pads and every driver stay.</p>
<h3>What changes</h3>
<figure class="frame">{fig_system()}
<figcaption>Only the amber box changes. The Nano takes over the old chip's lines to drivers that are already on the board,
so it never touches 12 V or mains itself.</figcaption></figure>
<h3>Finished build</h3>
<figure class="frame">{fig_plug()}
<figcaption>A 28-pin plug sits in the old chip's socket on a riser. Flying leads run to the Nano, which is wrapped and tucked beside the board.</figcaption></figure>
</section>

<section>
<h2>Parts to add</h2>
<figure class="frame">{fig_chain()}
<figcaption>The same four parts make both builds. The rig's leads become the plug's wiring.</figcaption></figure>
{parts}
<p>Catalogue numbers link to the Jaycar product pages; prices were read there on 28 November 2026.
The build also needs the Nano and its USB cable, a soldering iron, hot glue and insulation tape.</p>
<p>A single 28-pin machined socket, <a href="https://www.jaycar.com.au/28-pin-gold-insert-machined-pin-ic-socket/p/PI6466">PI6466</a> ($3.25),
can replace both PI6454 if it is the narrow kind. Jaycar's page does not say, so check in store that it drops into a PI6510.</p>
<h3>Stages</h3>
<div class="stages">
<div><span class="n">1</span><b>Bench check</b>Flash the rig sketch over USB. Nothing touches the fridge.</div>
<div><span class="n">2</span><b>Harness</b>Jumper leads from the chip socket to a breadboard. No solder.</div>
<div><span class="n">3</span><b>Sniff</b>The Nano listens while the old chip runs the fridge, and reports what every pin does.</div>
<div><span class="n">4</span><b>Swap</b>Old chip out. The Nano drives the fridge through the same leads for a day.</div>
<div class="solder"><span class="n">5</span><b>Deliver</b>Solder one plug from the proven map and fit it.</div>
</div>
<div class="warn"><b>Mains is close by.</b>The power board carries 240 V. Leave its cover on, and unplug the fridge at the wall before you plug, unplug or move
any lead on the main board. Run the laptop on battery whenever its USB cable is connected: it is not confirmed that the low-voltage side of this fridge is isolated from mains.</div>
<div class="note"><b>Where things stand.</b>Both sketches compile for the Nano; neither has run on hardware. Only 4 of the 28 socket pins are confirmed.
Stage 3 measures the rest. The Nano is wider than the socket and no pin lines up, so it never plugs in directly.</div>
</section>
<section>
<h2>Main board</h2>

<figure><div class="photo">{fig_board()}</div>
<figcaption>Main board GB-DG3-1058-MAIN-V1.0, component side. The yellow box is U1; the yellow dot is its pin 1.
The board is upside down in this photo relative to its printing.</figcaption></figure>
<ol class="callouts">
<li>Buzzer and its transistor Q4</li>
<li>ULN2003 driver for the 12 V fans</li>
<li>Fan plugs (FAN2 to FAN4, X12)</li>
<li>Q1, the compressor relay driver</li>
<li>Power header X15. <code>COM</code> is the compressor line</li>
<li>5 V regulator</li>
<li><b>U1, the chip being replaced</b> (sticker 1061-V1.0)</li>
<li>X14 to the display: digits, key line, decimal point</li>
<li>X1 to the display: segments</li>
<li>Three temperature sensor plugs</li>
<li>Segment driver and its resistors</li>
</ol>
</section>

<section>
<h2>Pinouts</h2>
<h3>Socket, pin by pin</h3>
<figure class="frame">{fig_socket()}
<figcaption>Pin 1 is at the notch end, which faces the fan plugs. Pins count down the left side and back up the right.
Solid tags are rig leads to the Nano; dashed tags get no link.</figcaption></figure>
{legend()}
<h3>Nano, lead by lead</h3>
<figure class="frame">{fig_nano()}
<figcaption>The two views are mirror images. On the rig the Nano lies on its back with the lead sockets pushed onto its pins, so the right-hand view is the one you work from. D13 is next to the USB socket on one side, D12 on the other.</figcaption></figure>
</section>

<section>
<h2><span class="num">1</span>Bench check</h2>
<p class="time">10 minutes. The fridge is not involved.</p>
<ol>
<li>Install Arduino IDE 2. Plug the Nano into the laptop.</li>
<li>Open <code>firmware/rig/rig.ino</code>. Choose <b>Tools &gt; Board &gt; Arduino AVR Boards &gt; Arduino Nano</b>.</li>
<li>Choose the port that appears when the Nano is plugged in (on a Mac, <code>/dev/cu.usbserial-…</code> or <code>cu.wchusbserial…</code>).</li>
<li>Click Upload. If it fails with "not in sync", set <b>Tools &gt; Processor &gt; ATmega328P (Old Bootloader)</b> and try again. Most clones need this.</li>
<li>Open the Serial Monitor at <b>115200 baud</b>, line ending <b>Newline</b>. You should see the help text below. Type <kbd>s</kbd> and Enter: you get a table of pins, all reading noise because nothing is connected.</li>
</ol>
<pre>--- beerctl rig ---
b 1 | b 2   which bank the D2-D5 leads are on (1: socket 1-4, 2: socket 25-28)
s           sniff: what every pin is doing (1.5 s)
t           states: which pins are high together (decodes the display scan)
w           watch: print pins as they change. any key stops
v           live volts on the analog-capable leads. any key stops
arm         allow driving. ONLY with the original chip out of the rig
h N / l N   drive socket pin N high / low      z N   release it
p N [ms]    pulse socket pin N high (default 300 ms)
x           release everything and disarm
bank 1, listening only</pre>
<div class="note"><b>If no port appears</b>the cable may be charge-only (try another), or the clone uses a CH340 USB chip
that an older macOS needs a driver for. Recent macOS versions include it.</div>
<p>If the Nano came with its header pins loose, solder them on now. Either side works for this build: the leads push straight onto the pins.</p>
</section>

<section>
<h2><span class="num">2</span>Build the harness</h2>
<p class="time">About 45 minutes. No soldering. Fridge unplugged throughout.</p>
<figure class="frame">{fig_stack()}
<figcaption>Jumper pins are square and would stretch the board's own socket, so they go into a cheap socket stacked on top of it.</figcaption></figure>
<ol>
<li>Unplug the fridge. Photograph U1 in place so its notch direction is on record, and put a tape flag next to pin 1.</li>
<li>Lever U1 out evenly from both ends and press it into the mini breadboard across the centre channel, notch to the left.</li>
<li>Press one PI6510 into the U1 socket, notch the same way as the chip was. This one takes the jumper pins and will be thrown away.</li>
<li>Run 28 plug-to-plug leads, one from each adapter socket hole to the breadboard hole beside the same chip pin (the solid numbered dots).
Do one side at a time and count from pin 1.</li>
<li>Lay the Nano on its back on something non-metal and tape it down. Push the socket end of a plug-to-socket lead onto each Nano pin in the
harness table, and put its plug end in the ringed hole of the matching chip row. 20 links in all.</li>
</ol>
<figure class="frame">{fig_breadboard()}
<figcaption>Each column of five holes is one chip pin: the pin itself, the lead from the fridge, and the link to the Nano.
Socket pins 6 to 12 go to the Nano pin with the same number, 1 to 4 go to D2 to D5, and 24 goes to the GND beside D2. Colours as on the previous page.</figcaption></figure>
</section>

<section>
<h2>Harness table</h2>
<p>The same list as the drawing. Tick each row as you place the link.</p>
{harness_table()}
<div class="note"><b>Bank 2.</b>The Nano has fewer pins than the socket. Pins 25 to 28 are checked in a second pass by
moving the four plug ends of the D2 to D5 links from chip rows 1 to 4 over to rows 25 to 28, then typing <kbd>b 2</kbd>.</div>
<div class="warn"><b>No link from socket pin 5 to the Nano.</b>On the rig the Nano is powered by USB and the fridge board
by its own supply. They share ground only. Pin 5 still goes to the old chip's row.</div>
</section>

<section>
<h2><span class="num">3</span>Sniff the original</h2>
<p class="time">20 to 30 minutes, most of it waiting for the compressor.</p>
<figure>{fig_modes()}</figure>
<ol>
<li>Laptop on battery. Plug in the Nano's USB <b>first</b>, open the Serial Monitor, then plug the fridge in.</li>
<li>The fridge should behave exactly as before: display lit, pads beep. If it does, the harness is proven.</li>
<li>Write down what the display shows (for example <code>12</code> on the left, <code>08</code> on the right). Type <kbd>s</kbd>, then <kbd>t</kbd>. Copy both outputs.</li>
<li>Type <kbd>w</kbd>. Touch each pad for two seconds, left to right, and note the order. Open and close the door.</li>
<li>Still in <kbd>w</kbd>: lower the setpoint well below the cabinet temperature and wait for the compressor
(it can take several minutes). Note when it starts. Raise the setpoint and note when it stops.</li>
<li>Type <kbd>v</kbd> and hold each temperature sensor in your fingers for 20 seconds, one at a time. Note which column moves for which sensor.</li>
<li>Unplug the fridge. Move the plug ends of the four D2 to D5 links from chip rows 1 to 4 to rows 25 to 28. Plug in again, type <kbd>b 2</kbd>, and repeat steps 3 to 5.</li>
<li>Save everything. The pin assignments in <code>firmware/beerctl/config.h</code> are filled in from it.</li>
</ol>
<h3>Reading the output</h3>
<pre>sock nano high% edges/s   Vmin  Vavg  Vmax  reading
  9   D9     31      250      -     -     -  pulsing (display scan / buzzer?)
 15   A6      -        -   2.31  2.32  2.33  steady mid level (sensor / key ladder?)
 16   A2     25      250   0.02  1.24  4.96  pulsing (display scan / buzzer?)
  1   D2      0        0      -     -     -  steady LOW</pre>
<p>(Illustrative, not a recording.) Four lines pulsing at about 25% each are the digit drives. Lines pulsing with
other duty cycles are segments. A line that sits at a steady middle voltage is a sensor. A line that changes only
while you touch a pad is the key line. A line that goes high when the compressor starts is the compressor.</p>
<div class="note"><b>If the display stays blank with the chip on the breadboard</b>check pins 5 and 24 first, then pin 23 (reset).
If those are right, the chip's clock may not tolerate the long leads on pins 21 and 22. Do not fight it:
skip to stage 4 and find the pins by driving them one at a time instead.</div>
</section>

<section>
<h2><span class="num">4</span>Swap: the Nano drives</h2>
<p class="time">An hour of checks, then leave it running for a day.</p>
<ol>
<li>Unplug the fridge. Lift the old chip off the breadboard and store it. All leads stay where they are.</li>
<li>USB in first, then the fridge. Type <kbd>arm</kbd>.</li>
<li>Confirm a segment by hand: drive one digit line and one segment line, for example <kbd>h 16</kbd> then <kbd>h 9</kbd>.
One segment of one digit should light. <kbd>x</kbd> releases everything.</li>
<li>Confirm each fan with a two-second pulse, for example <kbd>p 2 2000</kbd>.</li>
<li>Do not pulse the compressor pin. Stage 3 already identified it, and short-cycling a compressor is hard on it.
If stage 3 was skipped, pull the <code>COM</code> wire off header X15 first and listen for the relay instead.</li>
<li>Put the confirmed pins into <code>firmware/beerctl/config.h</code>, leaving <code>MAP_CONFIRMED 0</code>, and upload <code>beerctl</code>.
Display, pads and temperature now work, and the compressor, fans, light and buzzer are deliberately left alone.</li>
<li>Every segment lights for a second, then <code>BEER CTL</code> scrolls, then the temperatures. Touch each pad.
Check the cabinet reading against a thermometer.</li>
<li>Set <code>MAP_CONFIRMED 1</code>, upload again, and leave it running. The log prints every five seconds:</li>
</ol>
<pre>cab=6.42 evap=-- set=3.0 comp=1 wait=0 defrost=0 runmin=14</pre>
<figure class="frame">{fig_segments()}
<figcaption>Segment order in <code>PIN_SEG</code> is a, b, c, d, e, f, g, dp. Digit order in <code>PIN_DIGIT</code> is left to right.</figcaption></figure>
<div class="note"><b>Timers you will notice.</b>The compressor waits 3 minutes after power-up and rests 5 minutes between runs.
That is deliberate. On the rig the temperature can read up to a degree out, because the Nano is measuring against USB power
instead of the fridge's 5 V. It settles in stage 5.</div>
<h3>Ready to solder when</h3>
<ul class="check">
<li>All four digits show the right characters</li>
<li>All four pads respond, each as the right key</li>
<li>The compressor has started and stopped at least twice on its own</li>
<li>The condenser fan runs whenever the compressor does</li>
<li>The cabinet has reached the setpoint and held it overnight</li>
</ul>
</section>

<section>
<h2><span class="num">5</span>Deliver: the permanent plug</h2>
<p class="time">About two hours. This is the only soldering in the project.</p>
<p>The drawing of the finished plug is on the first page. Wire only the pins your confirmed map uses, plus 5 (5 V) and 24 (ground).</p>
<figure class="side">{fig_cup()}<figcaption>A machined socket's contact is a small cup. Tin it, tin the wire, reflow the two together.</figcaption></figure>
<ol>
<li>Push two PI6454 sockets end to end into the fresh PI6510, so they sit as one 28-pin block. Mark pin 1. The PI6510 is the riser: it holds the
two halves in line while you solder and stays under the plug for good.</li>
<li>Fridge unplugged. Move <b>one lead at a time</b>, starting at pin 1: pull the link's plug end out of breadboard row 1, snip the pin off,
strip 3 mm, tin it, and solder it into cup 1. Its other end never leaves the Nano, so nothing can end up on the wrong pin.</li>
<li>Repeat for every pin your confirmed map uses. Pull off and discard the links it does not use. If the map uses pins from both banks
(1 to 4 and 25 to 28 shared D2 to D5 on the rig), the extras go to a free Nano pin such as D13, and <code>config.h</code> is changed to match.</li>
<li>Add one new lead from cup 5 to the Nano's <b>5V</b> pin. Pin 24 to <b>GND</b> is already there. Leave VIN and 3V3 unconnected.</li>
<li>Meter check, before any glue: no two neighbouring cups shorted; pin 5 and pin 24 not shorted; each lead rings through to its cup.</li>
<li>Bury the joints in hot glue for strain relief. Wrap the Nano and its connectors in tape, leaving the USB socket exposed.</li>
<li>Pull the stretched rig socket and the rest of the harness out of U1. Press the plug in, still on its riser, with pin 1 at the notch end, and tuck the Nano clear of the fan plugs.</li>
<li>Power up. Check the same list as the end of stage 4. Trim the temperature with <code>CAL</code> in the settings menu if it is off against a thermometer.</li>
</ol>
<div class="warn"><b>USB after the build.</b>Plugging in USB for logs or an update is fine with the laptop on battery.
With the fridge unplugged, USB alone lights the display but not the fans or relay.</div>
</section>

<section>
<h2>Wiring, to scale</h2>
<figure class="frame">{fig_physical()}
<figcaption>Finished plug and Nano drawn from the standard KiCad footprints, with the Nano on its back as it sits in the build.
The Nano's rows are 15.24 mm apart and the socket's 7.62 mm, which is why the Nano cannot sit in the socket.
Leads are drawn short; the real ones are 150 mm. Bank 1 pin map; provisional until stage 3 confirms it. Either GND pin on the Nano will do for socket pin 24.</figcaption></figure>
<p>The same map is in <code>hardware/netlist.csv</code>.</p>
</section>

<section>
<h2>Schematic</h2>
<figure class="frame">{kicad_figure("schematic")}
<figcaption>The same wiring as a KiCad schematic, <code>hardware/beerctl-plug/beerctl-plug.kicad_sch</code>, written from <code>hardware/netlist.csv</code>
by <code>tools/schematic.py</code>. A tag is a net: the same name on the plug and on the Nano is one lead.</figcaption></figure>
</section>

<section>
<h2>Perfboard build</h2>
<figure class="frame">{kicad_figure("perfboard")}
<figcaption>The Nano standing over the socket on shop perfboard, with nothing to order. The Nano and the plug share the 2.54 mm pin spacing;
only their row widths differ, 6 holes against 3. The joints are listed in <code>hardware/perfboard.csv</code>, and the parts and steps are in <code>hardware/README.md</code>.</figcaption></figure>
<div class="warn"><b>Untested, and optional.</b>The flying-lead plug in stage 5 needs none of this. Plug pin 5 (5 V) sits beside D5, and plug pin 1 beside the Nano's GND pad:
neither pair may bridge. Try one post in a cup and offer the stack up to the fridge before making all 28, and build it only after stage 3 has confirmed every pin.</div>
</section>

<section>
<h2>Adapter board</h2>
<figure class="frame">{kicad_figure("adapter-board")}
<figcaption>The fabricated version of the perfboard build. It has to be ordered from a board house, and its plug pins are machined male pin strips, which Jaycar does not stock.
The Nano stands on socket strips on the front and the plug's pins leave the back.
It is <code>beerctl-plug.kicad_pcb</code> in the same folder, written by <code>tools/board.py</code>.</figcaption></figure>
<div class="warn"><b>Do not order it yet.</b>The board follows the bank 1 pin map. Have it made only after stage 3 has confirmed every pin,
and check that the Nano clears the parts around U1 when it stands over the socket.</div>
</section>

<section>
<h2>Using it</h2>
<table><thead><tr><th>Touch</th><th>Does</th></tr></thead><tbody>
<tr><td>UP / DOWN</td><td>First touch shows the setpoint. More touches change it; holding repeats. Saved after a few seconds.</td></tr>
<tr><td>LIGHT</td><td>Toggles the cabinet light. It turns itself off after 15 minutes.</td></tr>
<tr><td>MODE, tap</td><td>Shows a message straight away.</td></tr>
<tr><td>MODE, hold 2 s</td><td>Settings: <code>HYST</code>, <code>CAL</code>, <code>UNIT</code>, <code>TIC</code> (messages on or off), <code>BEEP</code>. UP / DOWN changes, MODE moves on.</td></tr>
</tbody></table>
<p>Left display: cabinet temperature. Right display: setpoint, 0 to 18 °C. <code>E1</code> means the cabinet sensor has failed,
and the compressor stays off. Messages are in <code>firmware/beerctl/messages.h</code>.</p>
<figure class="frame">{fig_thermostat()}
<figcaption>How the compressor follows the cabinet temperature. The delays protect the compressor from restarting against pressure.</figcaption></figure>
<h3>Running it cold</h3>
<ul>
<li>Below about 3 °C the evaporator frosts. The firmware forces a defrost pause after 6 hours of compressor run time. Keep the drain clear.</li>
<li>The compressor is cut below −0.5 °C whatever the setpoint, so cans do not burst.</li>
<li>Put the cabinet sensor mid-height in the airflow, not on the evaporator.</li>
</ul>
<h3>If something is wrong</h3>
<table><thead><tr><th>Symptom</th><th>Likely cause</th></tr></thead><tbody>
<tr><td>Wrong segments light</td><td>Order of <code>PIN_SEG</code> in <code>config.h</code>.</td></tr>
<tr><td>Display dark or inverted</td><td><code>SEG_ACTIVE_LOW</code> or <code>DIGIT_ACTIVE_LOW</code> is the wrong way round.</td></tr>
<tr><td>Pads do nothing</td><td><code>KEY_SOURCE</code> or the ladder voltages do not match what stage 3 showed.</td></tr>
<tr><td>Log says loads are NOT driven</td><td><code>MAP_CONFIRMED</code> is still 0.</td></tr>
<tr><td>Temperature far off</td><td><code>NTC_R25</code> / <code>NTC_BETA</code> (try 5k / 3470) or <code>SERIES_R</code>.</td></tr>
<tr><td>Compressor will not start</td><td>Within the 3 minute start-up or 5 minute rest timer; <code>wait=1</code> in the log.</td></tr>
</tbody></table>
</section>
"""
    page = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>beerctl build guide</title><style>{CSS}</style></head><body>{body}</body></html>'
    out = DOCS / "BUILD-GUIDE.html"
    out.write_text(page)
    pdf = DOCS / "BUILD-GUIDE.pdf"
    sandbox = ["--no-sandbox"] if sys.platform == "linux" and os.geteuid() == 0 else []   # Chrome refuses its sandbox as root
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", *sandbox,
                    f"--print-to-pdf={pdf}", out.as_uri()], check=True, capture_output=True)
    export_figures()
    export_netlist()
    print(out, pdf, sep="\n")


if __name__ == "__main__":
    build()
