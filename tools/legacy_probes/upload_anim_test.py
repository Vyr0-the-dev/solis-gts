#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QCY Watch GTS - BLE Watchface Upload (Native Python, BLEAK)
BLE üzerinden .bin dosyasını saate OTA ile yükler.
"""

import asyncio
import sys
import time
from pathlib import Path

# Import from tools directory
sys.path.insert(0, str(Path(__file__).parent))

from bleak import BleakClient, BleakScanner

# Default BLE Configuration
DEFAULT_MAC = '78:02:B7:E1:28:10'
TX_OTA_CHAR = '000034f1-0000-1000-8000-00805f9b34fb'
RX_OTA_UUID = '000033f2-0000-1000-8000-00805f9b34fb'
RX_DATA_UUID = '000034f2-0000-1000-8000-00805f9b34fb'
MTU_SIZE = 240
SECTOR_SIZE = 4096

class QCYWatchUploader:
    def __init__(self, mac_address=None):
        self.mac = mac_address or DEFAULT_MAC
        self.client = None
        self.rx_log = []
        self.progress_callback = None
        
    def set_progress_callback(self, callback):
        """Progress callback function"""
        self.progress_callback = callback
        
    def log_rx(self, sender, data):
        """BLE receive handler"""
        uuid_part = sender.uuid[-4:]
        self.rx_log.append((uuid_part, data))
        print(f"  [RX {uuid_part}] {data.hex(' ')}")
        
    async def connect_and_upload(self, bin_file_path):
        """Connect to watch and upload the watchface"""
        print(f"Scanning for watch {self.mac}...")
        
        device = await BleakScanner.find_device_by_address(self.mac, timeout=15.0)
        if not device:
            raise FileNotFoundError(f"Watch not found at {self.mac}. Make sure phone BT is OFF and watch screen is ON.")
        
        print(f"Found device: {device.name} | {device.address}")
        
        async with BleakClient(device, timeout=60.0) as client:
            self.client = client
            print(f"Connected. MTU: {client.mtu_size}")
            
            # Start notifications
            await client.start_notify(RX_OTA_UUID, self.log_rx)
            await client.start_notify(RX_DATA_UUID, self.log_rx)
            
            # Execute upload sequence
            await self._bind_sequence()
            await self._upload_sequence(bin_file_path)
            await self._finish_sequence()
            
        print("Upload completed successfully!")
    
    async def _bind_sequence(self):
        """Authentication handshake"""
        print("Step: Binding to watch...")
        
        # 1. Bind command
        bind_cmd = bytes([0x33, 0x01])
        await self.client.write_gatt_char(TX_OTA_CHAR, bind_cmd, response=False)
        print("  Sent bind command (33 01)")
        await asyncio.sleep(0.5)
        
        # 2. Time sync
        from datetime import datetime
        now = datetime.now()
        time_cmd = bytes([0xA3, now.year % 100, now.month, now.day, now.hour, now.minute, now.second, 0])
        await self.client.write_gatt_char(TX_OTA_CHAR, time_cmd, response=False)
        print(f"  Sent time sync (A3 {now.strftime('%y-%m-%d %H:%M:%S')})")
        await asyncio.sleep(0.5)
        
        print("  Bind sequence completed.\n")
    
    async def _upload_sequence(self, bin_file_path):
        """OTA upload sequence"""
        print("Step: Uploading watchface binary...")
        
        # Read binary file
        with open(bin_file_path, 'rb') as f:
            bin_data = f.read()
        
        print(f"  Binary size: {len(bin_data)} bytes ({len(bin_data)/1024:.1f} KB)")
        
        # Trigger OTA
        trigger_cmd = bytes([0x26, 0x02])
        await self.client.write_gatt_char(TX_OTA_CHAR, trigger_cmd, response=False)
        print("  Sent OTA trigger (26 02)")
        await asyncio.sleep(0.5)
        
        # Calculate chunks
        total_chunks = (len(bin_data) + MTU_SIZE - 1) // MTU_SIZE
        bytes_sent = 0
        sectors_completed = 0
        
        print(f"  Starting upload of {total_chunks} chunks...")
        
        # Upload chunks
        for i in range(total_chunks):
            start_idx = i * MTU_SIZE
            end_idx = min((i + 1) * MTU_SIZE, len(bin_data))
            chunk = bin_data[start_idx:end_idx]
            
            # Create packet: 0x27 + index + data
            packet = bytes([0x27, (i >> 8) & 0xFF, i & 0xFF]) + chunk
            
            await self.client.write_gatt_char(TX_OTA_CHAR, packet, response=False)
            bytes_sent += len(chunk)
            
            # Calculate progress
            progress_pct = int((bytes_sent / len(bin_data)) * 80) + 15  # Start at 15%, end at 95%
            
            # Update progress occasionally
            if i % 10 == 0 or i == total_chunks - 1:
                sector_progress = bytes_sent // SECTOR_SIZE
                if sector_progress > sectors_completed:
                    sectors_completed = sector_progress
                    print(f"    Sector {sectors_completed} completed ({bytes_sent}/{len(bin_data)} bytes)")
                
                if self.progress_callback:
                    self.progress_callback(progress_pct, f"Uploaded {bytes_sent}/{len(bin_data)} bytes")
                else:
                    print(f"    Uploaded {bytes_sent}/{len(bin_data)} bytes ({progress_pct}%)")
            
            # Throttle for stability
            if i > 0 and i % 10 == 0:
                await asyncio.sleep(0.100)  # Slow down every 10 packets
            else:
                await asyncio.sleep(0.020)  # 20ms delay between packets
        
        print(f"  Upload completed: {bytes_sent} bytes sent in {total_chunks} chunks\n")
    
    async def _finish_sequence(self):
        """Finish upload and apply watchface"""
        print("Step: Finishing upload...")
        
        # End command
        finish_cmd = bytes([0x26, 0x03, 0x00])
        await self.client.write_gatt_char(TX_OTA_CHAR, finish_cmd, response=False)
        print("  Sent finish command (26 03 00)")
        
        # Wait for application
        await asyncio.sleep(2.0)
        
        print("  Upload finished and watchface applied!\n")

def print_usage():
    print("QCY Watch GTS - BLE Watchface Uploader")
    print("Usage:")
    print("  python upload_anim_test.py <path_to_watchface.bin> [mac_address]")
    print("")
    print("Requirements:")
    print("- Phone Bluetooth must be OFF (watch only announces when disconnected)")
    print("- Watch screen must be ON and awake")
    print("- Ensure 'bleak' is installed in venv")
    print("")

async def main():
    if len(sys.argv) < 2:
        print_usage()
        return
    
    bin_path = sys.argv[1]
    mac_address = sys.argv[2] if len(sys.argv) > 2 else None
    
    # Validate binary file
    if not Path(bin_path).exists():
        print(f"Error: Binary file not found: {bin_path}")
        return
    
    uploader = QCYWatchUploader(mac_address)
    
    try:
        await uploader.connect_and_upload(bin_path)
        print("🎉 Watchface uploaded successfully! Please check your watch for the animation.")
    except Exception as e:
        print(f"❌ Upload failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())