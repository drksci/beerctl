# Build guide

Only 4 of the 28 socket pins are confirmed, so the build measures the rest before anything is soldered. A plug-in rig lets the Nano watch the original chip run the fridge, then run it itself through the same leads; the soldering happens once, at the end, against a pin map that has already been seen working. A print-ready version of this page is in [BUILD-GUIDE.pdf](BUILD-GUIDE.pdf).

Nothing here has been run on the fridge yet. Parts are listed in the [README](../README.md#parts), and the board, both pinouts and the harness table are in [hardware.md](hardware.md).

> [!WARNING]
> The power board carries 240 V for the compressor relay and transformer. Leave its cover on, and unplug the fridge at the wall before plugging, unplugging or moving any lead on the main board. It is not confirmed that the low-voltage side of this fridge is isolated from mains, so run the laptop on battery whenever its USB cable is connected to the rig.

> [!CAUTION]
> The Nano does not drop into the socket. It is wider than the old chip and no pin lines up: the socket has 5 V on pin 5 and ground on pin 24. Everything reaches the socket through leads.

<p align="center"><img src="img/rig-modes.svg" alt="The rig in the sniff stage, with the old chip in control and the Nano listening, and in the swap stage, with the chip removed and the Nano driving" width="900"></p>

## Bench check

About 10 minutes, with the fridge not involved.

1. Install Arduino IDE 2 and plug the Nano into the laptop.
2. Open `firmware/rig/rig.ino` and choose **Tools > Board > Arduino AVR Boards > Arduino Nano**.
3. Choose the port that appears when the Nano is plugged in (on a Mac, `/dev/cu.usbserial-…` or `cu.wchusbserial…`).
4. Click Upload. If it fails with "not in sync", set **Tools > Processor > ATmega328P (Old Bootloader)** and try again. Most clones need this.
5. Open the Serial Monitor at **115200 baud**, line ending **Newline**. The help text below appears. Type `s` and Enter for a table of pins, all reading noise because nothing is connected.

```
--- beerctl rig ---
b 1 | b 2   which bank the D2-D5 leads are on (1: socket 1-4, 2: socket 25-28)
s           sniff: what every pin is doing (1.5 s)
t           states: which pins are high together (decodes the display scan)
w           watch: print pins as they change. any key stops
v           live volts on the analog-capable leads. any key stops
arm         allow driving. ONLY with the original chip out of the rig
h N / l N   drive socket pin N high / low      z N   release it
p N [ms]    pulse socket pin N high (default 300 ms)
x           release everything and disarm
bank 1, listening only
```

If no port appears, the cable may be charge-only, or the clone uses a CH340 USB chip that an older macOS needs a driver for. A Nano that came with loose header pins needs them soldered on now; either side works, because the leads push straight onto the pins.

## Harness

About 45 minutes, no soldering, fridge unplugged throughout.

<p align="center"><img src="img/adapter-stack.svg" alt="Side view of jumper leads plugged into a sacrificial IC socket stacked on the board's own socket" width="900"></p>

Jumper pins are square and would stretch the board's own socket, so they go into a cheap socket stacked on top of it.

1. Unplug the fridge. Photograph U1 in place so its notch direction is on record, and put a tape flag next to pin 1.
2. Lever U1 out evenly from both ends and press it into the mini breadboard across the centre channel, notch to the left.
3. Press one PI6510 into the U1 socket, notch the same way as the chip was. This one takes the jumper pins and will be thrown away.
4. Run 28 plug-to-plug leads, one from each adapter socket hole to the breadboard hole beside the same chip pin (the solid numbered dots). Do one side at a time and count from pin 1.
5. Lay the Nano on its back on something non-metal and tape it down. Push the socket end of a plug-to-socket lead onto each Nano pin in the [harness table](hardware.md#harness), and put its plug end in the ringed hole of the matching chip row. That makes 20 links.

<p align="center"><img src="img/breadboard.svg" alt="Mini breadboard with the old chip across the centre, a numbered lead beside each pin and a ringed hole for each link to the Nano" width="900"></p>

Each column of five holes is one chip pin: the pin itself, the lead from the fridge, and the link to the Nano. Socket pin 5 gets no link to the Nano on the rig. The Nano is powered by USB and the fridge board by its own supply, and the two share ground only.

## Sniff

20 to 30 minutes, most of it waiting for the compressor. The old chip runs the fridge from the breadboard and the Nano drives nothing.

1. Laptop on battery. Plug in the Nano's USB **first**, open the Serial Monitor, then plug the fridge in.
2. The fridge should behave exactly as before, with the display lit and the pads beeping. If it does, the harness is proven.
3. Write down what the display shows (for example `12` on the left, `08` on the right). Type `s`, then `t`, and copy both outputs.
4. Type `w`. Touch each pad for two seconds, left to right, and note the order. Open and close the door.
5. Still in `w`, lower the setpoint well below the cabinet temperature and wait for the compressor, which can take several minutes. Note when it starts. Raise the setpoint and note when it stops.
6. Type `v` and hold each temperature sensor in the fingers for 20 seconds, one at a time. Note which column moves for which sensor.
7. Unplug the fridge. Move the plug ends of the four D2 to D5 links from chip rows 1 to 4 to rows 25 to 28. Plug in again, type `b 2`, and repeat steps 3 to 5.
8. Save everything. The pin assignments in `firmware/beerctl/config.h` are filled in from it.

The `s` table has one row per socket pin. This sample is illustrative, not a recording:

```
sock nano high% edges/s   Vmin  Vavg  Vmax  reading
  9   D9     31      250      -     -     -  pulsing (display scan / buzzer?)
 15   A6      -        -   2.31  2.32  2.33  steady mid level (sensor / key ladder?)
 16   A2     25      250   0.02  1.24  4.96  pulsing (display scan / buzzer?)
  1   D2      0        0      -     -     -  steady LOW
```

Four lines pulsing at about 25% each are the digit drives, and lines pulsing with other duty cycles are segments. A line that sits at a steady middle voltage is a sensor. A line that changes only while a pad is touched is the key line, and a line that goes high when the compressor starts is the compressor.

If the display stays blank with the chip on the breadboard, check pins 5 and 24 first, then pin 23 (reset). If those are right, the chip's clock may not tolerate the long leads on pins 21 and 22. There is no point fighting it: skip to the next stage and find the pins by driving them one at a time.

## Swap

An hour of checks, then a day of running.

1. Unplug the fridge. Lift the old chip off the breadboard and store it. All leads stay where they are.
2. USB in first, then the fridge. Type `arm`.
3. Confirm a segment by hand by driving one digit line and one segment line, for example `h 16` then `h 9`. One segment of one digit should light. `x` releases everything.
4. Confirm each fan with a two-second pulse, for example `p 2 2000`.
5. Do not pulse the compressor pin. The sniff stage already identified it, and short-cycling a compressor is hard on it. If the sniff was skipped, pull the `COM` wire off header X15 first and listen for the relay.
6. Put the confirmed pins into `firmware/beerctl/config.h`, leaving `MAP_CONFIRMED 0`, and upload `beerctl`. The display, pads and temperature now work, and the compressor, fans, light and buzzer are deliberately left alone.
7. Every segment lights for a second, then `BEER CTL` scrolls, then the temperatures. Touch each pad, and check the cabinet reading against a thermometer.
8. Set `MAP_CONFIRMED 1`, upload again, and leave it running.

<p align="center"><img src="img/segments.svg" alt="Seven-segment naming, the four-digit display layout and how a row of the t output maps to a digit" width="900"></p>

Segment order in `PIN_SEG` is a, b, c, d, e, f, g, dp, and digit order in `PIN_DIGIT` is left to right. On the rig the temperature can read up to a degree out, because the Nano measures against USB power and not the fridge's 5 V.

The plug is ready to solder when all of these hold:

- [ ] All four digits show the right characters
- [ ] All four pads respond, each as the right key
- [ ] The compressor has started and stopped at least twice on its own
- [ ] The condenser fan runs whenever the compressor does
- [ ] The cabinet has reached the setpoint and held it overnight

## Deliver

About two hours, and the only soldering in the project.

<p align="center"><img src="img/finished-build.svg" alt="The 28-pin plug from above with a wire in each used cup, and installed on its riser with leads to the Nano" width="900"></p>

<img src="img/solder-cup.svg" alt="Cross-section of wires soldered into machined socket cups" width="260" align="right">

1. Push two PI6454 sockets end to end into the fresh PI6510, so they sit as one 28-pin block, and mark pin 1. The PI6510 is the riser: it holds the two halves in line during soldering and stays under the plug for good.
2. Fridge unplugged. Move **one lead at a time**, starting at pin 1: pull the link's plug end out of breadboard row 1, snip the pin off, strip 3 mm, tin it, and solder it into cup 1. Its other end never leaves the Nano, so nothing can end up on the wrong pin.
3. Repeat for every pin the confirmed map uses, and pull off the links it does not use. If the map uses pins from both banks (1 to 4 and 25 to 28 shared D2 to D5 on the rig), the extras go to a free Nano pin such as D13, and `config.h` is changed to match.
4. Add one new lead from cup 5 to the Nano's **5V** pin. Pin 24 to **GND** is already there. Leave VIN and 3V3 unconnected.
5. Meter check, before any glue: no two neighbouring cups shorted, pin 5 and pin 24 not shorted, and each lead rings through to its cup.
6. Bury the joints in hot glue for strain relief. Wrap the Nano and its connectors in tape, leaving the USB socket exposed.
7. Pull the stretched rig socket and the rest of the harness out of U1. Press the plug in, still on its riser, with pin 1 at the notch end, and tuck the Nano clear of the fan plugs.
8. Power up and run the checklist from the swap stage again. Trim the temperature with `CAL` in the settings menu if it is off against a thermometer.

A machined socket's contact is a small cup: tin it, tin the wire, and reflow the two together. Whether the PI6454's legs seat properly in a PI6510 is untested, so step 1 doubles as the fit check.

Plugging in USB after the build, for logs or a firmware update, is fine with the laptop on battery. With the fridge unplugged, USB alone lights the display and not the fans or relay.

Day-to-day operation is covered in [usage.md](usage.md).
