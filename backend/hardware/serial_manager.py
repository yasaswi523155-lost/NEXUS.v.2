from dataclasses import dataclass

import serial


@dataclass
class SerialStatus:
    state: str
    port: str
    detail: str


class SerialManager:
    def __init__(self, port: str, baud_rate: int = 115200):
        self.port = port
        self.baud_rate = baud_rate

    def open(self):
        try:
            return serial.Serial(self.port, self.baud_rate, timeout=1)
        except serial.SerialException as error:
            return None

    def status(self) -> SerialStatus:
        try:
            connection = serial.Serial(self.port, self.baud_rate, timeout=0.2)
            connection.close()
            return SerialStatus("CONNECTED", self.port, "Serial port opened successfully.")
        except serial.SerialException as error:
            return SerialStatus("DISCONNECTED", self.port, str(error))
