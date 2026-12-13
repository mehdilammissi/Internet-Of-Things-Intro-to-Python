"""Quick GPIO test helper for Raspberry Pi LED and button."""

import time

try:
    import RPi.GPIO as GPIO  # type: ignore
except ImportError:
    GPIO = None


def main():
    if GPIO is None:
        print("RPi.GPIO not installed on this machine; skipping GPIO pin toggle.")
        return
    pin = 17
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(pin, GPIO.OUT)
    try:
        for _ in range(3):
            GPIO.output(pin, GPIO.HIGH)
            time.sleep(0.3)
            GPIO.output(pin, GPIO.LOW)
            time.sleep(0.3)
        print("GPIO test complete.")
    finally:
        GPIO.cleanup()


if __name__ == "__main__":
    main()
