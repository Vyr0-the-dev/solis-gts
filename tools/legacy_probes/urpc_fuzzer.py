import asyncio
import sys
import os
APK_PYTHON_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "recon", "qcy_apk", "qcy_unzipped", "assets", "python"))
sys.path.append(APK_PYTHON_DIR)

from bleak import BleakClient, BleakScanner
from mcf.mcf_utils import crc16
import traceback

MAC_ADDRESS = "78:02:B7:E1:28:10"
MCF_FRAME_HEAD = bytes.fromhex('FC')
MCF_FRAME_END_SIGN = bytes.fromhex('CF')

# uRPC _link_up packet (from TransLayer and uRPC protocol)
LINK_UP_PKT = bytes.fromhex('01fe01001066666900018108005f6c696e6b5f7570')

def pack_mcf_frame(pkt):
    frame_len = 5 + 3 + len(pkt)
    frame = bytearray()
    frame += MCF_FRAME_HEAD
    frame.append((frame_len >> 8) & 0xFF)
    frame.append(frame_len & 0xFF)
    frame.append(1) # frame id
    frame.append(0) # reserve
    frame += pkt
    
    crc = crc16(frame[1:])
    frame.append((crc >> 8) & 0xFF)
    frame.append(crc & 0xFF)
    
    frame += MCF_FRAME_END_SIGN
    return frame

async def test_channel(client, rx_uuid, tx_uuid):
    print(f"\n--- Testing Pair TX: {tx_uuid}, RX: {rx_uuid} ---")
    
    response_received = False
    
    def on_notify(sender, data):
        nonlocal response_received
        print(f"!!! SUCCESS !!! Received response on {rx_uuid}: {data.hex()}")
        response_received = True

    try:
        await client.start_notify(rx_uuid, on_notify)
    except Exception as e:
        print(f"Failed to subscribe to {rx_uuid}: {e}")
        return False
        
    await asyncio.sleep(0.5)
    
    try:
        frame = pack_mcf_frame(LINK_UP_PKT)
        print(f"Sending frame: {frame.hex()}")
        
        # Chunking
        chunk_size = 20
        for i in range(0, len(frame), chunk_size):
            chunk = frame[i:i+chunk_size]
            # Some characteristics might not support write-without-response
            try:
                await client.write_gatt_char(tx_uuid, chunk, response=False)
            except Exception:
                await client.write_gatt_char(tx_uuid, chunk, response=True)
                
        # Wait for response
        for _ in range(10): # wait 2 seconds
            if response_received:
                break
            await asyncio.sleep(0.2)
            
    except Exception as e:
        print(f"Failed to write to {tx_uuid}: {e}")
        
    try:
        await client.stop_notify(rx_uuid)
    except:
        pass
        
    return response_received

async def main():
    print("Scanning...")
    device = await BleakScanner.find_device_by_address(MAC_ADDRESS, timeout=10.0)
    if not device:
        print("Device not found")
        return
        
    async with BleakClient(device, timeout=20.0) as client:
        print("Connected!")
        
        # Gather characteristics
        notifies = []
        writes = []
        for service in client.services:
            for char in service.characteristics:
                if 'notify' in char.properties or 'indicate' in char.properties:
                    notifies.append(char.uuid)
                if 'write' in char.properties or 'write-without-response' in char.properties:
                    writes.append(char.uuid)
                    
        print(f"Found {len(writes)} write chars and {len(notifies)} notify chars.")
        
        # We will try matching services first
        for service in client.services:
            s_writes = [c.uuid for c in service.characteristics if 'write' in c.properties or 'write-without-response' in c.properties]
            s_notifies = [c.uuid for c in service.characteristics if 'notify' in c.properties or 'indicate' in c.properties]
            
            for tx in s_writes:
                for rx in s_notifies:
                    success = await test_channel(client, rx, tx)
                    if success:
                        print(f"\n>>> FOUND WORKING CHANNEL: TX={tx} RX={rx} <<<")
                        return

        print("Finished fuzzing. No channels responded to _link_up.")

if __name__ == "__main__":
    asyncio.run(main())
