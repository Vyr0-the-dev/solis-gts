"""
Final comprehensive watch exploration:
1. Full GATT descriptor dump (including descriptors we missed)
2. All OTA command combos (after proper bind+time sync)
3. Goodix DFU channel exploration (60ff/61ff)
4. 6287 DFU channel write test (safe small command)
5. Full notification capture during all operations
"""
import asyncio
from bleak import BleakClient, BleakScanner
from datetime import datetime

MAC = "78:02:B7:E1:28:10"
TX_OTA = "000034f1-0000-1000-8000-00805f9b34fb"
RX_NOTIFY = "000033f2-0000-1000-8000-00805f9b34fb"


async def main():
    print("=" * 60)
    print("FINAL COMPREHENSIVE WATCH EXPLORATION")
    print("=" * 60)
    
    device = await BleakScanner.find_device_by_address(MAC, timeout=10.0)
    if not device:
        print("Watch not found!")
        return

    async with BleakClient(device, timeout=30.0) as client:
        print(f"Connected: {client.is_connected}")
        
        all_notifications = []
        
        def notification_handler(sender, data):
            all_notifications.append((sender.uuid if hasattr(sender, 'uuid') else str(sender), data))
        
        # Subscribe to all known notify chars
        notify_chars = [
            RX_NOTIFY,         # 33f2
            "000034f2-0000-1000-8000-00805f9b34fb",  # 34f2
            "0000fd04-0000-1000-8000-00805f9b34fb",  # fd04 encrypted
            "00006487-3c17-d293-8e48-14fe2e4da212",  # 6487 DFU notify
        ]
        for char_uuid in notify_chars:
            try:
                await client.start_notify(char_uuid, notification_handler)
                print(f"  Subscribed: {char_uuid[:8]}")
            except Exception as e:
                print(f"  {char_uuid[:8]}: {e}")
        
        # PHASE 1: Full GATT descriptor dump
        print("\n--- PHASE 1: Full GATT Service/Characteristic/Descriptor Dump ---")
        for service in client.services:
            print(f"\n[Service] {service.uuid} ({service.description})")
            for char in service.characteristics:
                print(f"  [Char] {char.uuid} props={','.join(char.properties)}")
                for desc in char.descriptors:
                    try:
                        val = await client.read_gatt_char(desc.uuid)
                        hex_str = val.hex()[:40]
                        print(f"    [Desc] {desc.uuid}: {hex_str}")
                    except Exception as e:
                        pass  # Some descriptors fail
        
        # PHASE 2: OTA handshake + extended commands
        print("\n--- PHASE 2: OTA Protocol Commands (after handshake) ---")
        all_notifications.clear()
        
        # Bind
        await client.write_gatt_char(TX_OTA, bytes([0x33, 0x01]), response=False)
        await asyncio.sleep(0.5)
        print("  Sent: 33 01 (bind)")
        
        # Time sync
        now = datetime.now()
        time_cmd = bytes([0xA3, int(str(now.year)[2:]), now.month, now.day, 
                         now.hour, now.minute, now.second, 0])
        await client.write_gatt_char(TX_OTA, time_cmd, response=False)
        await asyncio.sleep(0.5)
        print(f"  Sent: A3 {time_cmd[1:].hex()} (time sync)")
        
        # Try various OTA commands
        ota_commands = [
            (bytes([0x26, 0x01]), "26 01 - unknown cmd 1"),
            (bytes([0x26, 0x02]), "26 02 - start OTA"),
            (bytes([0x26, 0x03]), "26 03 - finish OTA (no 00 suffix)"),
            (bytes([0x26, 0x04]), "26 04 - unknown cmd 4"),
            (bytes([0x26, 0x05]), "26 05 - unknown cmd 5"),
            (bytes([0x26, 0x06]), "26 06 - unknown cmd 6"),
            (bytes([0x26, 0x07]), "26 07 - unknown cmd 7"),
            (bytes([0x26, 0x08]), "26 08 - unknown cmd 8"),
            (bytes([0x26, 0x09]), "26 09 - unknown cmd 9"),
            (bytes([0x26, 0x0A]), "26 0A - unknown cmd 10"),
            (bytes([0x26, 0x0B]), "26 0B - unknown cmd 11"),
            (bytes([0x26, 0x10]), "26 10 - unknown cmd 16"),
            (bytes([0x26, 0x20]), "26 20 - unknown cmd 32"),
            (bytes([0x26, 0x30]), "26 30 - unknown cmd 48"),
            (bytes([0x26, 0xFF]), "26 FF - max cmd"),
            (bytes([0x33, 0x00]), "33 00 - reset bind?"),
            (bytes([0x33, 0x02]), "33 02 - unbind?"),
            (bytes([0x33, 0x03]), "33 03 - unknown 33 cmd"),
            (bytes([0xA3, 0x01]), "A3 01 - time set v2"),
        ]
        
        for cmd_bytes, cmd_name in ota_commands:
            all_notifications.clear()
            await client.write_gatt_char(TX_OTA, cmd_bytes, response=False)
            await asyncio.sleep(1.0)
            if all_notifications:
                for sender_uuid, data in all_notifications:
                    print(f"  {cmd_name} -> {data.hex()} from {sender_uuid}")
            else:
                print(f"  {cmd_name} -> [no response]")
        
        # PHASE 3: Goodix DFU (60ff/61ff)
        print("\n--- PHASE 3: Goodix DFU Channel ---")
        try:
            # Read status
            dfu_tx = "00006001-0000-1000-8000-00805f9b34fb"
            dfu_notify = "00006002-0000-1000-8000-00805f9b34fb"
            
            # Try to read current state
            try:
                val = await client.read_gatt_char(dfu_tx)
                print(f"  60ff TX: {val.hex()}")
            except Exception as e:
                print(f"  60ff TX: {e}")
            
            try:
                val = await client.read_gatt_char(dfu_notify)
                print(f"  60ff RX: {val.hex()}")
            except Exception as e:
                print(f"  60ff RX: {e}")
                
            # Try to write DFU init command (0x01 = init?)
            all_notifications.clear()
            await client.write_gatt_char(dfu_tx, bytes([0x01, 0x00]), response=False)
            await asyncio.sleep(1.0)
            if all_notifications:
                for sender_uuid, data in all_notifications:
                    print(f"  DFU init response: {data.hex()}")
            
            # Try DFU command 0x06 (Get Version?)
            all_notifications.clear()
            await client.write_gatt_char(dfu_tx, bytes([0x06]), response=False)
            await asyncio.sleep(1.0)
            if all_notifications:
                for sender_uuid, data in all_notifications:
                    print(f"  DFU get version response: {data.hex()}")
                    
        except Exception as e:
            print(f"  DFU error: {e}")
        
        # PHASE 4: 6287 DFU channel
        print("\n--- PHASE 4: 6287 DFU Channel ---")
        try:
            dfu6287_tx = "00006387-3c17-d293-8e48-14fe2e4da212"
            # Try a simple init
            all_notifications.clear()
            await client.write_gatt_char(dfu6287_tx, bytes([0x01]), response=False)
            await asyncio.sleep(1.0)
            if all_notifications:
                for sender_uuid, data in all_notifications:
                    print(f"  6287 response: {data.hex()}")
            else:
                print("  6287: [no response]")
        except Exception as e:
            print(f"  6287 error: {e}")
        
        print(f"\n--- Total notifications captured: {len(all_notifications)} ---")
        print("=== COMPLETE ===")

asyncio.run(main())