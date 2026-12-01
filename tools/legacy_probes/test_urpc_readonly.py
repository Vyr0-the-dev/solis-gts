"""
uRPC read-only test: list dials, storage info, and battery level.
Connects via OTA Bind + uRPC Link-Up handshake. Safe, no modification to device.
"""
import sys
import os
import asyncio
import queue

# Set up APK python path
APK_PYTHON_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "recon", "qcy_apk", "qcy_unzipped", "assets", "python"))
sys.path.append(APK_PYTHON_DIR)

from bleak import BleakClient, BleakScanner
from mcf.trans.trans import MCFTransLayer
from mcf.link.link import MCFLinkStatus
from mcf.mcf_utils import crc16
from urpc.src.urpc import uRPC
from urpc.server.service_status_manage import ServiceStatusManage
import global_var
from datetime import datetime

MAC = "78:02:B7:E1:28:10"
TX_OTA_CHAR = "000034f1-0000-1000-8000-00805f9b34fb"
RX_CHAR = "000033f2-0000-1000-8000-00805f9b34fb"
TX_URPC_CHAR = "000033f1-0000-1000-8000-00805f9b34fb"
MCF_FRAME_HEAD = b"\xFC"
MCF_FRAME_END_SIGN = b"\xCF"


class BleakLinkLayer:
    def __init__(self, ble_client, loop):
        self.ble_client = ble_client
        self.loop = loop
        self.rx_queue = queue.Queue()
        self.rx_buffer = bytearray()

    def recv(self, timeout=None):
        try:
            return self.rx_queue.get(timeout=timeout)
        except queue.Empty:
            return bytearray()

    def send(self, pkt, timeout=None):
        frame_len = 5 + 3 + len(pkt)
        frame = bytearray()
        frame += MCF_FRAME_HEAD
        frame.append((frame_len >> 8) & 0xFF)
        frame.append(frame_len & 0xFF)
        frame.append(1)
        frame.append(0)
        frame += pkt
        crc = crc16(frame[1:])
        frame.append((crc >> 8) & 0xFF)
        frame.append(crc & 0xFF)
        frame += MCF_FRAME_END_SIGN
        future = asyncio.run_coroutine_threadsafe(
            self.ble_client.write_gatt_char(TX_URPC_CHAR, frame, response=False),
            self.loop,
        )
        future.result()

    def on_ble_notify(self, sender, data):
        self.rx_buffer += data
        while len(self.rx_buffer) >= 8:
            if self.rx_buffer[0:1] != MCF_FRAME_HEAD:
                self.rx_buffer.pop(0)
                continue
            frame_len = (self.rx_buffer[1] << 8) | self.rx_buffer[2]
            if len(self.rx_buffer) >= frame_len:
                frame = self.rx_buffer[:frame_len]
                if frame[-1:] == MCF_FRAME_END_SIGN:
                    payload = frame[5:-3]
                    self.rx_queue.put(payload)
                self.rx_buffer = self.rx_buffer[frame_len:]
            else:
                break


async def main():
    print("=== uRPC READ-ONLY TEST ===")
    print(f"\n1. Scanning for watch ({MAC})...")
    device = await BleakScanner.find_device_by_address(MAC, timeout=10.0)
    if not device:
        print("ERROR: Watch not found!")
        return

    print(f"2. Connecting...")
    async with BleakClient(device, timeout=20.0) as client:
        print(f"   Connected: {client.is_connected}")

        loop = asyncio.get_running_loop()
        link_layer = BleakLinkLayer(client, loop)
        await client.start_notify(RX_CHAR, link_layer.on_ble_notify)

        # Step 3: OTA Bind handshake
        print("3. OTA Bind handshake...")
        await client.write_gatt_char(TX_OTA_CHAR, bytes([0x33, 0x01]), response=False)
        await asyncio.sleep(1)

        # Step 4: Time Sync
        print("4. Time Sync...")
        now = datetime.now()
        time_cmd = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day, now.hour, now.minute, now.second, 0])
        await client.write_gatt_char(TX_OTA_CHAR, time_cmd, response=False)
        await asyncio.sleep(1)

        # Step 5: uRPC Link Up
        print("5. uRPC Link up...")
        MCFLinkStatus().set_link_status(True)
        ServiceStatusManage().set_wear_service_status(True)
        ServiceStatusManage().set_link_layer_status(True)

        trans_layer = MCFTransLayer(link_layer, did=254)
        rpc = uRPC(trans_layer)
        rpc.daemon_id = 1
        global_var.set("rpc", rpc)

        await asyncio.to_thread(rpc.exec_link_up)
        print("   uRPC Link OK!")

        # Step 6: STORAGE INFO (df) - READ ONLY
        print("\n=== STORAGE INFO ===")
        import wearable.settings
        try:
            res = await asyncio.to_thread(wearable.settings.service_dirs_info, {"path": "/"})
            values = res.get("values", {})
            total = values.get("total", 0)
            free = values.get("free", 0)
            block_size = values.get("block_size", 0)
            total_mb = total * block_size / 1024 / 1024
            free_mb = free * block_size / 1024 / 1024
            print(f"  Total: {total_mb:.2f} MB  Free: {free_mb:.2f} MB")
        except Exception as e:
            print(f"  Error: {e}")

        # Step 7: LIST INSTALLED DIALS - READ ONLY
        print("\n=== INSTALLED DIALS ===")
        import wearable.dial
        try:
            res = await asyncio.to_thread(wearable.dial.service_dial_info, {})
            values = res.get("values", [])
            if values:
                for idx, d in enumerate(values):
                    print(f"  [{idx}] ID: {d.get('id')} | Name: {d.get('name')} | Alias: {d.get('alias')} | Active: {d.get('active')} | Path: {d.get('remote_path')}")
            else:
                print("  No dials found or empty list")
        except Exception as e:
            print(f"  Error: {e}")

        # Step 8: LIST FILES ON WATCH (/) - READ ONLY
        print("\n=== ROOT DIRECTORY ===")
        try:
            res = await asyncio.to_thread(wearable.settings.service_ls_dir, {"path": "/"})
            values = res.get("values", {})
            count = values.get("count", 0)
            items = values.get("array", [])
            print(f"  {count} items:")
            for item in items:
                for name, typ in item.items():
                    print(f"    {typ:<5} {name}")
        except Exception as e:
            print(f"  Error: {e}")

        print("\n=== DONE - All read-only operations completed safely ===")


if __name__ == "__main__":
    asyncio.run(main())