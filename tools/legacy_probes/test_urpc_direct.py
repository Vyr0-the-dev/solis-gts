"""
uRPC direct exploration - bypass _link_up, try _dev_info and _ping directly.
"""
import sys
import os
import asyncio
import queue
import json

APK_PYTHON_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "recon", "qcy_apk", "qcy_unzipped", "assets", "python"))
sys.path.append(APK_PYTHON_DIR)

from bleak import BleakClient, BleakScanner
from mcf.trans.trans import MCFTransLayer
from mcf.link.link import MCFLinkStatus
from mcf.mcf_utils import crc16
from urpc.server.service_status_manage import ServiceStatusManage
from urpc.src.urpc import uRPC, HEARBEAT_SERVICE, DEV_INFO_SERVICE
from urpc.src.ffi import Arg, U8, ARRAY, U32
import global_var
from datetime import datetime
import wearable

MAC = "78:02:B7:E1:28:10"
TX_OTA_CHAR = "000034f1-0000-1000-8000-00805f9b34fb"
RX_CHAR = "000033f2-0000-1000-8000-00805f9b34fb"
TX_URPC_CHAR = "000033f1-0000-1000-8000-00805f9b34fb"
MCF_HEAD = b"\xFC"
MCF_END = b"\xCF"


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
        frame += MCF_HEAD
        frame.append((frame_len >> 8) & 0xFF)
        frame.append(frame_len & 0xFF)
        frame.append(1)
        frame.append(0)
        frame += pkt
        crc = crc16(frame[1:])
        frame.append((crc >> 8) & 0xFF)
        frame.append(crc & 0xFF)
        frame += MCF_END
        future = asyncio.run_coroutine_threadsafe(
            self.ble_client.write_gatt_char(TX_URPC_CHAR, frame, response=False),
            self.loop,
        )
        future.result()

    def on_ble_notify(self, sender, data):
        self.rx_buffer += data
        while len(self.rx_buffer) >= 8:
            if self.rx_buffer[0:1] != MCF_HEAD:
                self.rx_buffer.pop(0)
                continue
            frame_len = (self.rx_buffer[1] << 8) | self.rx_buffer[2]
            if len(self.rx_buffer) >= frame_len:
                frame = self.rx_buffer[:frame_len]
                if frame[-1:] == MCF_END:
                    payload = frame[5:-3]
                    self.rx_queue.put(payload)
                self.rx_buffer = self.rx_buffer[frame_len:]
            else:
                break


async def main():
    print("=== uRPC DIRECT EXPLORATION ===")
    device = await BleakScanner.find_device_by_address(MAC, timeout=10.0)
    if not device:
        print("Watch not found!")
        return

    async with BleakClient(device, timeout=30.0) as client:
        print(f"Connected: {client.is_connected}")
        loop = asyncio.get_running_loop()
        link_layer = BleakLinkLayer(client, loop)
        await client.start_notify(RX_CHAR, link_layer.on_ble_notify)

        # OTA Bind
        print("\n1. OTA Bind...")
        await client.write_gatt_char(TX_OTA_CHAR, bytes([0x33, 0x01]), response=False)
        await asyncio.sleep(1)

        # Time Sync
        print("2. Time Sync...")
        now = datetime.now()
        time_cmd = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day, now.hour, now.minute, now.second, 0])
        await client.write_gatt_char(TX_OTA_CHAR, time_cmd, response=False)
        await asyncio.sleep(1)

        # uRPC setup - DON'T call exec_link_up() since the watch may not support it
        MCFLinkStatus().set_link_status(True)
        ServiceStatusManage().set_wear_service_status(True)
        ServiceStatusManage().set_link_layer_status(True)

        trans_layer = MCFTransLayer(link_layer, did=254)
        rpc = uRPC(trans_layer)
        rpc.daemon_id = 1
        global_var.set("rpc", rpc)

        # Try device info FFI functions directly (bypass _link_up)
        print("\n3. Trying _dev_info FFI...")
        try:
            args = [Arg(U8 | ARRAY, bytearray("_dev_info", encoding="utf8"))]
            result = rpc.exec_ffi_func(1, "_dev_info", args, need_ack=False, need_rsp=False, timeout=3)
            print(f"  _dev_info result: {result}")
        except Exception as e:
            print(f"  _dev_info failed: {e}")

        # Now try wearable imports for dial info (these use the uRPC internally)
        print("\n4. Trying wearable.dial.service_dial_info...")
        try:
            import wearable.dial
            res = wearable.dial.service_dial_info({})
            print(f"  Dial info: {res}")
        except Exception as e:
            print(f"  Dial info failed: {e}")

        # Try wearable settings for dir listing
        print("\n5. Trying wearable.settings.service_ls_dir...")
        try:
            import wearable.settings
            res = wearable.settings.service_ls_dir({"path": "/"})
            print(f"  Root dir: {res}")
        except Exception as e:
            print(f"  Dir listing failed: {e}")

        # Try wearable settings for storage info
        print("\n6. Trying wearable.settings.service_dirs_info...")
        try:
            import wearable.settings
            res = wearable.settings.service_dirs_info({"path": "/"})
            print(f"  Storage: {res}")
        except Exception as e:
            print(f"  Storage info failed: {e}")

        print("\n=== DONE ===")


if __name__ == "__main__":
    asyncio.run(main())