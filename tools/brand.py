#!/usr/bin/env python3
"""README artwork: the hero banner (light and dark), the build stages strip and the three ways to finish.

Writes docs/img/hero-light.svg, hero-dark.svg, stages.svg and finish.svg in the
guide's figure style. The hero's display is animated with CSS and shows real
frames: the seven-segment patterns come from firmware/beerctl/font.h and the
words from firmware/beerctl/messages.h. Needs nothing but Python.

    python3 tools/brand.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "docs" / "img"
INK, MUTE, FAINT, LINE, SUNKEN, CARD, PAPER = "#0c0c0b", "#46443f", "#595854", "#cbc7be", "#f1f0ec", "#ffffff", "#fbfaf7"
AMBER, PINK, BLUE, TEAL, RED = "#c27a00", "#c2338b", "#1f6feb", "#0e8a8a", "#e5484d"
SANS = "Inter, system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def T(x, y, t, size=13, fill=INK, anchor="start", weight=400, mono=False, extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}"'
            + (f' font-family="{MONO}"' if mono else "") + f'{extra}>{t}</text>')


def chip(x, y, text, col, fill="none", tcol=None, h=26):
    w = round(len(text) * 6.9 + 22)
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{col}" stroke-width="1.5"/>'
            + T(x + w / 2, y + h / 2 + 3.8, text, 10.5, tcol or col, "middle", 600, True, ' letter-spacing="1"'), w)


# ---------------------------------------------------------------- seven-segment display, from the firmware's own font
def font():
    """Character -> segment bits (bit 0 = a ... bit 6 = g, bit 7 = dp), read from firmware/beerctl/font.h."""
    src = (ROOT / "firmware" / "beerctl" / "font.h").read_text()
    digits = [int(v, 16) for v in re.findall(r"0x[0-9A-Fa-f]{2}", src.split("FONT_DIGITS[10]")[1].split("};")[0])]
    alpha = [int(v, 16) for v in re.findall(r"^\s*(0x[0-9A-Fa-f]{2}),", src.split("FONT_ALPHA[26]")[1].split("};")[0], re.M)]
    f = {str(i): b for i, b in enumerate(digits)}
    f.update({chr(65 + i): b for i, b in enumerate(alpha)})
    f.update({"-": 0x40, "?": 0x53, " ": 0x00})
    return f


def cells(text, f):
    """Text to four cells of segment bits. A '.' lights the decimal point of the cell before it."""
    out = []
    for ch in text:
        if ch == "." and out:
            out[-1] |= 0x80
        else:
            out.append(f[ch.upper()])
    return (out + [0, 0, 0, 0])[:4]


SEGS = {  # polygons in a 60 x 104 cell
    0: "13,2 47,2 52,7 47,12 13,12 8,7", 1: "53,9 58,14 58,45 53,50 48,45 48,14", 2: "53,54 58,59 58,90 53,95 48,90 48,59",
    3: "13,92 47,92 52,97 47,102 13,102 8,97", 4: "7,54 12,59 12,90 7,95 2,90 2,59", 5: "7,9 12,14 12,45 7,50 2,45 2,14",
    6: "13,47 47,47 52,52 47,57 13,57 8,52",
}


def digit(x, y, k, bits, on, off=None):
    o = f'<g transform="translate({x} {y}) scale({k}) skewX(-5)">'
    for i, pts in SEGS.items():
        lit = bits >> i & 1
        if lit or off:
            o += f'<polygon points="{pts}" fill="{on if lit else off}"/>'
    if bits & 0x80 or off:
        o += f'<circle cx="67" cy="97" r="5" fill="{on if bits & 0x80 else off}"/>'
    return o + "</g>"


def messages():
    src = (ROOT / "firmware" / "beerctl" / "messages.h").read_text()
    return re.findall(r'PROGMEM = "([^"]+)"', src)


def frames(f):
    """(four cells, seconds) for the hero: temperature and setpoint, then words from messages.h the way the firmware shows them."""
    known = messages()
    temp = (cells("3.2 3", f), 3.2)
    out = [temp]
    for word in ("BEER?", "ICE COLD", "HOT?", "CHEERS"):
        assert word in known, word
        if len(word) <= 4:
            out.append((cells(word, f), 1.6))
        else:                                                      # longer words scroll one cell at a time
            pad = "    " + word + "    "
            out += [(cells(pad[i:i + 4], f), 0.32) for i in range(1, len(pad) - 4)]
        out.append(temp)
    return out[:-1]


def display(x, y, k, f, glass, off, on=RED):
    """The four digits as an animated stack of frames. The first frame shows wherever animation does not run."""
    fr = frames(f)
    total = sum(d for _c, d in fr)
    css, body, t = "", "", 0.0
    gap = 76 * k
    xs = [x, x + gap, x + 2 * gap + 34 * k, x + 3 * gap + 34 * k]
    body += "".join(digit(px, y, k, 0x7F | 0x80, off) for px in xs)                    # unlit segments, always there
    for i, (c, d) in enumerate(fr):
        a, b = 100 * t / total, 100 * (t + d) / total
        css += (f"@keyframes b{i}{{0%{{opacity:0}}{a:.2f}%{{opacity:1}}{b:.2f}%{{opacity:0}}100%{{opacity:0}}}}"
                f".b{i}{{animation:b{i} {total:.2f}s step-end infinite}}")
        body += f'<g class="b{i}" opacity="{1 if i == 0 else 0}">' + "".join(digit(px, y, k, bits, on) for px, bits in zip(xs, c)) + "</g>"
        t += d
    css += "@media (prefers-reduced-motion:reduce){[class^=b]{animation:none}}"
    return f"<style>{css}</style>{body}", xs


def hero(dark):
    f = font()
    bg, ink, mute, line, glass, off = ((INK, PAPER, "#a8a49b", "#46443f", "#000000", "#1c1b19") if dark
                                       else (SUNKEN, INK, MUTE, LINE, INK, "#22211f"))
    W, H = 1280, 440
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
         f'aria-label="beerctl: a wine cooler becomes a beer fridge. The fridge display shows 3.2 degrees and a setpoint of 3, then BEER?" font-family="{SANS}">',
         f'<rect width="{W}" height="{H}" fill="{bg}"/>']
    o.append(T(56, 92, "OMEGA / NEIL PERRY NPW46 · WINE COOLER TO BEER FRIDGE", 11, mute, weight=500, mono=True, extra=' letter-spacing="1.8"'))
    o.append(T(50, 204, "beerctl", 118, ink, weight=800, extra=' letter-spacing="-5.5"'))
    o.append(T(56, 258, "One chip out, one Arduino Nano in.", 23, ink, weight=600, extra=' letter-spacing="-0.3"'))
    o.append(T(56, 290, "The display, the touch pads and every driver stay where they are.", 16.5, mute))
    x = 56
    for text, col in (("ARDUINO NANO", ink), ("28-PIN SOCKET PLUG", ink), ("0 TO 18 °C", ink), ("NOT YET RUN ON THE FRIDGE", "#e09a1a" if dark else AMBER)):
        c, w = chip(x, 334, text, col)
        o.append(c)
        x += w + 10
    # the glass
    gx, gy, gw, gh = 742, 64, 482, 312
    o.append(f'<rect x="{gx}" y="{gy}" width="{gw}" height="{gh}" fill="{glass}"' + (f' stroke="{line}" stroke-width="1.5"' if dark else "") + "/>")
    disp, xs = display(gx + 62, gy + 62, 1.22, f, glass, off)
    o.append(T(xs[0] + 2, gy + 44, "REL", 10.5, "#8a877f", weight=500, mono=True, extra=' letter-spacing="1.6"'))
    o.append(T(xs[2] + 2, gy + 44, "SET", 10.5, "#8a877f", weight=500, mono=True, extra=' letter-spacing="1.6"'))
    o.append(f'<circle cx="{gx + gw - 44}" cy="{gy + 40}" r="4.5" fill="{RED}"/>')
    o.append(T(gx + gw - 56, gy + 44, "RUN", 10.5, "#8a877f", "end", 500, True, ' letter-spacing="1.6"'))
    o.append(disp)
    py = gy + gh - 62
    o.append(f'<line x1="{gx + 40}" y1="{py - 26}" x2="{gx + gw - 40}" y2="{py - 26}" stroke="#2a2927"/>')
    icons = {"UP": "M-7,4 L0,-5 L7,4", "DOWN": "M-7,-4 L0,5 L7,-4", "LIGHT": "M-6,0 A6,6 0 1 1 6,0 A6,6 0 1 1 -6,0 M0,-11 V-9 M0,9 V11 M-11,0 H-9 M9,0 H11",
             "MODE": "M-7,-5 H7 M-7,0 H7 M-7,5 H7"}
    for i, (name, d) in enumerate(icons.items()):
        cx = gx + 76 + i * ((gw - 152) / 3)
        o.append(f'<circle cx="{cx:.1f}" cy="{py}" r="19" fill="none" stroke="#5c5a55" stroke-width="1.5"/>')
        o.append(f'<path d="{d}" transform="translate({cx:.1f} {py})" fill="none" stroke="#cbc7be" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')
        o.append(T(f"{cx:.1f}", py + 40, name, 9.5, "#8a877f", "middle", 500, True, ' letter-spacing="1.4"'))
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- build stages
STAGES = [("Bench check", "Flash the rig sketch over USB. The fridge is not involved.", "no solder"),
          ("Harness", "Jumper leads from the chip socket to a breadboard that holds the old chip.", "no solder"),
          ("Sniff", "The Nano reports what every socket pin does while the old chip is in control.", "no solder"),
          ("Swap", "The old chip comes out. The Nano drives the fridge through the same leads for a day.", "no solder"),
          ("Deliver", "The proven leads are soldered into one plug, which goes into the socket.", "one plug")]


def wrap(text, n):
    lines, cur = [], ""
    for w in text.split():
        if len(cur) + len(w) + 1 > n:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return lines + [cur]


def stages():
    W, H, cw, gap, x0 = 1280, 262, 228, 14, 28
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="The five build stages: bench check, harness, sniff, swap, deliver" font-family="{SANS}">',
         f'<rect width="{W}" height="{H}" fill="{SUNKEN}"/>']
    o.append(f'<line x1="{x0 + 18}" y1="54" x2="{x0 + 4 * (cw + gap) + 18}" y2="54" stroke="{INK}" stroke-width="1.5"/>')
    for i, (name, text, solder) in enumerate(STAGES):
        x = x0 + i * (cw + gap)
        last = i == len(STAGES) - 1
        o.append(f'<rect x="{x}" y="36" width="36" height="36" fill="{AMBER if last else INK}"/>')
        o.append(T(x + 18, 60, str(i + 1), 15, PAPER, "middle", 500, True))
        o.append(f'<rect x="{x}" y="88" width="{cw}" height="146" fill="{CARD}" stroke="{LINE}"/>')
        o.append(T(x + 16, 120, name, 19, INK, weight=800, extra=' letter-spacing="-0.4"'))
        for j, line in enumerate(wrap(text, 30)):
            o.append(T(x + 16, 146 + j * 18, line, 12.5, MUTE))
        c, _w = chip(x + 16, 196, solder.upper(), AMBER if last else FAINT, h=22)
        o.append(c)
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- three ways to finish
def finish():
    W, H, cw, gap, x0 = 1280, 400, 398, 15, 28
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Three ways to finish the plug: flying leads, perfboard, fabricated board" font-family="{SANS}">',
         f'<rect width="{W}" height="{H}" fill="{SUNKEN}"/>']

    def base(cx, y, left=150, right=150):
        """Main board, U1 socket, riser and plug, centred on cx with the plug's top at y."""
        s = f'<rect x="{cx - left}" y="{y + 60}" width="{left + right}" height="9" fill="#b08d57"/>'
        for k, (h, col) in enumerate(((16, "#46443f"), (14, "#8a877f"), (16, INK))):
            yy = y + k * 19
            s += f'<rect x="{cx - 84}" y="{yy}" width="168" height="{h}" fill="{col}"/>'
            if k < 2:
                s += "".join(f'<rect x="{cx - 76 + i * 11.6:.1f}" y="{yy + h}" width="3" height="4" fill="#b8860b"/>' for i in range(14))
        return s

    def nano(x, y, w=150, label="NANO"):
        return (f'<rect x="{x}" y="{y}" width="{w}" height="22" fill="#0b5394"/><rect x="{x + w - 4}" y="{y + 4}" width="14" height="14" fill="#bdb9b0"/>'
                + T(x + w / 2, y + 15.5, label, 10.5, "#ffffff", "middle", 600, True, ' letter-spacing="1.2"'))
    cards = [("Flying leads", "THE BUILD GUIDE'S WAY", INK,
              ["A lead soldered into each cup of the plug,", "the Nano tucked beside the board."],
              ["Jaycar parts only", "docs/build-guide.md"]),
             ("Perfboard", "NOTHING TO ORDER · UNTESTED", AMBER,
              ["The Nano stands over the socket on shop", "perfboard, on wire posts in the plug's cups."],
              ["Jaycar parts only", "hardware/perfboard.csv"]),
             ("Fabricated board", "HAS TO BE ORDERED · UNTESTED", FAINT,
              ["A routed two-layer board. Its plug pins", "are strips Jaycar does not stock."],
              ["Board house + pin strips", "hardware/beerctl-plug/"])]
    for i, (name, kicker, col, text, foot) in enumerate(cards):
        x = x0 + i * (cw + gap)
        cx = x + cw / 2
        o.append(f'<rect x="{x}" y="28" width="{cw}" height="{H - 56}" fill="{CARD}" stroke="{LINE}"/>')
        o.append(f'<rect x="{x}" y="28" width="{cw}" height="4" fill="{col}"/>')
        o.append(T(x + 22, 66, kicker, 10, col if col != FAINT else MUTE, weight=600, mono=True, extra=' letter-spacing="1.3"'))
        o.append(T(x + 22, 98, name, 24, INK, weight=800, extra=' letter-spacing="-0.6"'))
        y = 196
        if i == 0:
            bx = cx - 62
            o.append(base(bx, y, 112, 236))
            for k in range(7):                                    # leads arcing from the plug to the Nano
                sx = bx - 60 + k * 20
                o.append(f'<path d="M{sx},{y} C{sx},{y - 50 - k * 4} {cx + 40},{y - 70 + k * 3} {cx + 78},{y - 22}" fill="none" stroke="{[PINK, PINK, "#8a3ffc", "#d9730d", "#d9730d", BLUE, TEAL][k]}" stroke-width="2.2"/>')
            o.append(nano(cx + 30, y - 22, 126))
        else:
            o.append(base(cx, y))
            board = "#b08d57" if i == 1 else "#1f7a4d"
            o.append("".join(f'<rect x="{cx - 76 + k * 11.6:.1f}" y="{y - 20}" width="2.4" height="20" fill="#b8860b"/>' for k in range(14)))
            o.append(f'<rect x="{cx - 128}" y="{y - 28}" width="256" height="8" fill="{board}"/>')
            o.append("".join(f'<rect x="{cx - 100 + k * 14.3:.1f}" y="{y - 40}" width="4" height="12" fill="#141413"/>' for k in range(15)))
            o.append(nano(cx - 106, y - 62, 212))
        for j, line in enumerate(text):
            o.append(T(x + 22, 300 + j * 19, line, 13, MUTE))
        o.append(f'<line x1="{x + 22}" y1="338" x2="{x + cw - 22}" y2="338" stroke="{LINE}"/>')
        o.append(T(x + 22, 359, foot[0], 12, INK, weight=600))
        o.append(T(x + cw - 22, 359, foot[1], 10.5, FAINT, "end", 500, True))
    o.append("</svg>")
    return "".join(o)


def build():
    IMG.mkdir(exist_ok=True)
    (IMG / "hero-light.svg").write_text(hero(False))
    (IMG / "hero-dark.svg").write_text(hero(True))
    (IMG / "stages.svg").write_text(stages())
    (IMG / "finish.svg").write_text(finish())


if __name__ == "__main__":
    build()
    print("wrote hero-light.svg, hero-dark.svg, stages.svg, finish.svg")
