from __future__ import annotations


class GPIOOutputs:
    def __init__(self, enable: bool, pins: dict) -> None:
        self.enabled = enable
        self.pins = pins
        self._gpio = None
        self._outputs = {}
        if enable:
            try:
                import RPi.GPIO as GPIO
                self._gpio = GPIO
                GPIO.setwarnings(False)
                GPIO.setmode(GPIO.BCM)
                for name, pin in pins.items():
                    GPIO.setup(pin, GPIO.OUT)
                    GPIO.output(pin, GPIO.LOW)
            except Exception:
                self.enabled = False
                self._gpio = None

    def set(self, name: str, active: bool) -> bool:
        if not self.enabled or self._gpio is None:
            return False
        pin = self.pins.get(name)
        if pin is None:
            return False
        level = self._gpio.HIGH if active else self._gpio.LOW
        self._gpio.output(pin, level)
        self._outputs[name] = active
        return True

    def apply_traffic(self, traffic: dict) -> None:
        self.set("green", traffic.get("green", False))
        self.set("amber", traffic.get("amber", False))
        self.set("red", traffic.get("red", False))

    def alert(self, active: bool) -> None:
        self.set("buzzer", active)
        self.set("red", active)

    def cleanup(self) -> None:
        if self.enabled and self._gpio is not None:
            self._gpio.cleanup()


class LCD1602:
    def __init__(self, enable: bool, i2c_address: int = 0x27) -> None:
        self.enabled = enable
        self.i2c_address = i2c_address
        self._device = None
        if enable:
            try:
                from RPLCD.i2c import CharLCD
                self._device = CharLCD(
                    "PCF8574",
                    i2c_address,
                    cols=16,
                    rows=2,
                    charmap="A02",
                )
            except Exception:
                self.enabled = False

    def write(self, line1: str, line2: str = "") -> bool:
        if not self.enabled or self._device is None:
            return False
        try:
            self._device.clear()
            self._device.write_string(line1[:16])
            self._device.crlf()
            self._device.write_string(line2[:16])
            return True
        except Exception:
            return False
