"""MicroPython firmware for ESP32 Smart Night Light bench."""

import time
from machine import ADC, Pin, PWM

ldr = ADC(Pin(34))
ldr.atten(ADC.ATTN_11DB)
ldr.width(ADC.WIDTH_12BIT)

led_pwm = PWM(Pin(25), freq=1000)
led_pwm.duty(0)


def read_light_pct():
    raw = ldr.read()
    pct = (raw / 4095.0) * 100.0
    return max(0.0, min(100.0, round(pct, 1)))


def set_lamp_pct(pct):
    pct = max(0, min(100, int(pct)))
    duty_10bit = int((pct / 100.0) * 1023)
    led_pwm.duty(duty_10bit)


def main():
    while True:
        try:
            cmd = input().strip()
        except EOFError:
            time.sleep(0.1)
            continue
        if not cmd:
            continue
        if cmd == "READ_LIGHT":
            print(read_light_pct())
        elif cmd.startswith("SET_LAMP "):
            parts = cmd.split()
            if len(parts) == 2:
                try:
                    set_lamp_pct(int(float(parts[1])))
                except ValueError:
                    pass


if __name__ == "__main__":
    main()
