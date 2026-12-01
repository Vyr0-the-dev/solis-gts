import asyncio
import sys
import os
import queue
import threading

# Add the python directory inside QCY APK to the path
APK_PYTHON_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "recon", "qcy_apk", "qcy_unzipped", "assets", "python"))
sys.path.append(APK_PYTHON_DIR)

from bleak import BleakClient, BleakScanner

from mcf.trans.trans import MCFTransLayer
from mcf.link.link import MCFLinkStatus
from mcf.mcf_utils import crc16
from urpc.src.urpc import uRPC
from wearable import UDBD_SERVER_VER_NUM

# Candidate TX (Write) and RX (Notify) characteristic UUIDs. (JieLi standard)
# We test these vendor specific services.
TX_CHAR_UUID = "000033f1-0000-1000-8000-00805f9b34fb"
RX_CHAR_UUID = "000033f2-0000-1000-8000-00805f9b34fb"
MAC_ADDRESS = "78:02:B7:E1:28:10"

# MCF_FRAME constants
MCF_FRAME_HEAD = bytes.fromhex('FC')
MCF_FRAME_END_SIGN = bytes.fromhex('CF')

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
        frame = self._pack_mcf_frame(pkt)
        print(f"[BleakLinkLayer] BLE TX -> {frame.hex()}")
        
        # Windows/Bleak MTU chunking (20 bytes is generally safe)
        chunk_size = 20
        for i in range(0, len(frame), chunk_size):
            chunk = frame[i:i+chunk_size]
            future = asyncio.run_coroutine_threadsafe(
                self.ble_client.write_gatt_char(TX_CHAR_UUID, chunk, response=False),
                self.loop
            )
            future.result() # Wait for write
        
    def _pack_mcf_frame(self, pkt):
        # MCF_UART_FRAME_HEAD_LEN = 5, MCF_UART_FRAME_TAIL_LEN = 3 (2 bytes CRC + 1 byte END_SIGN)
        frame_len = 5 + 3 + len(pkt)
        frame = bytearray()
        frame += MCF_FRAME_HEAD
        frame.append((frame_len >> 8) & 0xFF)
        frame.append(frame_len & 0xFF)
        frame.append(1) # frame id dummy
        frame.append(0) # reserve
        frame += pkt
        
        crc = crc16(frame[1:])
        frame.append((crc >> 8) & 0xFF)
        frame.append(crc & 0xFF)
        
        frame += MCF_FRAME_END_SIGN
        return frame

    def on_ble_notify(self, sender, data):
        print(f"[BleakLinkLayer] BLE RX <- {data.hex()}")
        self.rx_buffer += data
        self._parse_mcf_frames()
        
    def _parse_mcf_frames(self):
        # Basic MCF Frame parser
        while len(self.rx_buffer) >= 8:
            if self.rx_buffer[0:1] != MCF_FRAME_HEAD:
                self.rx_buffer.pop(0) # Seek sync
                continue
                
            frame_len = (self.rx_buffer[1] << 8) | self.rx_buffer[2]
            if len(self.rx_buffer) >= frame_len:
                frame = self.rx_buffer[:frame_len]
                if frame[-1:] == MCF_FRAME_END_SIGN:
                    payload = frame[5:-3]
                    self.rx_queue.put(payload)
                self.rx_buffer = self.rx_buffer[frame_len:]
            else:
                break # Wait for the rest of the packet

async def main():
    print(f"[{MAC_ADDRESS}] Connecting to watch... (Scanning first)")
    device = await BleakScanner.find_device_by_address(MAC_ADDRESS, timeout=10.0)
    if not device:
        print("Device not found! Please wake up the watch screen.")
        return
        
    async with BleakClient(device, timeout=20.0) as client:
        print("Connected! Starting notify...")
        
        loop = asyncio.get_running_loop()
        link_layer = BleakLinkLayer(client, loop)
        
        await client.start_notify(RX_CHAR_UUID, link_layer.on_ble_notify)
        
        # Set Link Status to True so MCFTransLayer can send
        MCFLinkStatus().set_link_status(True)
        
        # Initializing QCY stack
        trans_layer = MCFTransLayer(link_layer, did=254) # App did is generally 254
        urpc_client = uRPC(trans_layer)
        urpc_client.daemon_id = 1 # Watch daemon is generally 1
        
        print("\n--- Sending uRPC _link_up ---")
        try:
            # _link_up auth sequence
            await asyncio.to_thread(urpc_client.exec_link_up)
            print("_link_up successful!")
        except Exception as e:
            print(f"_link_up Error: {e}")
            
        await asyncio.sleep(2)
        
if __name__ == "__main__":
    asyncio.run(main())
