import asyncio
from bleak import BleakClient

MAC_ADDRESS = "78:02:B7:E1:28:10"

async def main():
    print(f"Bağlanılıyor: {MAC_ADDRESS}...")
    try:
        async with BleakClient(MAC_ADDRESS, timeout=10.0) as client:
            print(f"Bağlandı: {client.is_connected}")
            
            print("\n--- Servisler ve Karakteristikler ---")
            for service in client.services:
                print(f"[Service] {service.uuid} - {service.description}")
                for char in service.characteristics:
                    props = ",".join(char.properties)
                    print(f"    - [Char] {char.uuid} ({props})")
    except Exception as e:
        print(f"Hata: {e}")

if __name__ == "__main__":
    asyncio.run(main())
