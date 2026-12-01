import asyncio
from bleak import BleakScanner

async def main():
    print("Bluetooth cihazları taranıyor...")
    devices = await BleakScanner.discover(timeout=10.0)
    found = False
    for d in devices:
        if d.name and "QCY" in d.name:
            print(f"BULDUM: {d.name} -> {d.address}")
            found = True
        elif d.name:
            # Diğer isimlendirilmiş cihazlar (belki ismi değişti)
            pass
            
    if not found:
        print("QCY isminde bir cihaz bulunamadı! Acaba saat uyku modunda mı veya MAC'i mi gizledi?")
        print("Bulunan tüm cihazlar:")
        for d in devices:
            if d.name:
                print(f" - {d.name} ({d.address})")

if __name__ == "__main__":
    asyncio.run(main())
