"""The same board with an ESP32-S3 module. No real board exists to compare
with, and the core is not checked against a datasheet. It would not work as
it is: the 200 mA regulator is too small for this module's radio, and no
wyred check says so (see easyduino-encoding-notes.md)."""

from wyred import use
from easyduino_corpus.easyduino_rp2040 import Easyduino
from easyduino_corpus.lib_esp32s3 import Esp32S3Core


class EasyduinoEsp32S3(Easyduino, intent="easyduino_esp32s3"):
    core = use(Esp32S3Core)
