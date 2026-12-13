# esp32_main.py: bench firmware for the ESP32 DevKit (MicroPython).
# Save it ON THE BOARD under the name main.py. It then starts at every power-up.
# After that the board is driven from Python on the Pi (bench.py), over the USB cable.
#
# Every 100 ms it prints one line: L=<light 0..1023> B=<button 0|1>
# It obeys three commands: led <0..255> brightness of the LED on GPIO25
# matrix <n> ignored (the ESP32 has no matrix)
# hello answers ID bench-esp32 1
#
# Wiring: 3V3 -> LDR -> GPIO34 -> 10 kOhm -> GND (the Week 8 divider)
# GPIO25 -> 330 Ohm -> LED -> GND
# GPIO26 -> push button -> GND (optional)

import sys
import time
import select
from machine import ADC, Pin, PWM

adc = ADC(Pin(34))
adc.atten(ADC.ATTN_11DB)                  # full 0..3.3 V range
led = PWM(Pin(25), freq=1000)
led.duty_u16(0)
button = Pin(26, Pin.IN, Pin.PULL_UP)     # pressed = 0
heart = Pin(2, Pin.OUT)                   # the on-board LED

poll = select.poll()
poll.register(sys.stdin, select.POLLIN)

def obey(text):
    if text.startswith("led "):
        try:
            value = max(0, min(255, int(text[4:])))
        except ValueError:
            return
        led.duty_u16(value * 257)         # 0..255 -> 0..65535
    elif text == "hello":
        print("ID bench-esp32 1")

line = ""
pressed = False
last = time.ticks_ms()

while True:
    while poll.poll(0):
        ch = sys.stdin.read(1)
        if ch in ("\n", "\r"):
            if line:
                obey(line)
                line = ""
        elif len(line) < 31:
            line += ch

    if button.value() == 0:
        pressed = True

    now = time.ticks_ms()
    if time.ticks_diff(now, last) >= 100:
        last = now
        print("L=%d B=%d" % (adc.read_u16() >> 6, 1 if pressed else 0))
        pressed = False
        heart.value((now // 500) % 2)
    time.sleep_ms(5)
