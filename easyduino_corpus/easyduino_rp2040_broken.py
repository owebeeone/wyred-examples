"""Deliberately wrong: the two LED pins are exchanged. Every rule accepts this
design, because it is a legal circuit. It is not the real board's circuit, so
easyduino_agreement.py must reject it."""

from wyred import Refinement, pin


class EasyduinoRp2040Broken(Refinement, of="easyduino_rp2040",
                            emits="easyduino_rp2040_broken"):
    ops = (pin("led_b.drive", unit=25), pin("usb_sense.tap", unit=24),
           pin("led_a.drive", unit=23))
