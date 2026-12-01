import asyncio
from bleak import BleakScanner

async def scan_for_devices():
    print("BLE cihazları taranıyor... Lütfen bekleyin (5 saniye).")
    devices = await BleakScanner.discover(timeout=5.0)
    found = False
    print("\n--- TARAMA SONUÇLARI ---")
    for d in devices:
        name = d.name or "Unknown"
        # QCY Watch GTS genelde "QCY Watch GTS" veya benzer bir isimle yayın yapar
        if "QCY" in name or "GTS" in name or "WA22GTSA" in name or "Watch" in name:
            print(f"BULDUM: İsim: {name} - MAC: {d.address}")
            found = True
            
    if not found:
        print("Olası bir QCY / Watch cihazı bulunamadı.")
        print("Lütfen saatin telefonla olan bağlantısını kesin (veya telefonun Bluetooth'unu kapatın) ve script'i tekrar çalıştırın.")
        
    print("------------------------\n")

if __name__ == "__main__":
    asyncio.run(scan_for_devices())
