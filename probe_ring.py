"""Check R09 advertisements, GATT services and battery without Home Assistant."""

import argparse
import asyncio
import sys
from pathlib import Path

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

sys.path.insert(0, str(Path(__file__).parent / "custom_components" / "colmi_r09"))
from const import CMD_BATTERY, PACKET_SIZE, RX_CHAR_UUID, TX_CHAR_UUID


async def probe(address: str) -> None:
    def matches(device, advertisement):
        if device.address.upper() != address.upper():
            return False
        print(f"{device.name} {device.address} {advertisement.rssi} dBm", flush=True)
        return True

    device = await BleakScanner.find_device_by_filter(matches, timeout=30)
    if device is None:
        raise SystemExit("No advertisement received in 30 seconds")

    readings = asyncio.Queue()

    def receive(_, data):
        if len(data) >= 4 and data[0] == CMD_BATTERY and data[1] <= 100:
            readings.put_nowait(data[1])

    print("Connecting and discovering GATT services...", flush=True)
    async with BleakClient(device, timeout=30) as client:
        await client.start_notify(TX_CHAR_UUID, receive)
        print("Requesting battery...", flush=True)
        packet = bytearray(PACKET_SIZE)
        packet[0] = packet[-1] = CMD_BATTERY
        await client.write_gatt_char(RX_CHAR_UUID, packet, response=False)
        level = await asyncio.wait_for(readings.get(), 10)
        print(f"Battery: {level}%")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("address")
    try:
        asyncio.run(probe(parser.parse_args().address))
    except (BleakError, OSError, asyncio.TimeoutError) as error:
        sys.exit(f"{type(error).__name__}: {str(error) or 'Bluetooth operation timed out'}")
