import asyncio
from bleak import BleakClient, BleakScanner

MAC_ADDRESS = "78:02:B7:E1:28:10"

async def main():
    print(f"Cihaz aranıyor: {MAC_ADDRESS}")
    device = await BleakScanner.find_device_by_address(MAC_ADDRESS, timeout=10.0)
    if not device:
        print("Cihaz bulunamadı!")
        return
        
    print("Bağlanılıyor...")
    async with BleakClient(device) as client:
        print("Bağlandı! Servisler listeleniyor:")
        for service in client.services:
            print(f"[Service] {service.uuid}: {service.description}")
            for char in service.characteristics:
                print(f"  |-- [Characteristic] {char.uuid}: {char.properties}")
                for desc in char.descriptors:
                    print(f"      |-- [Descriptor] {desc.uuid}")

if __name__ == "__main__":
    asyncio.run(main())
