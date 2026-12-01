import asyncio
from bleak import BleakClient

MAC_ADDRESS = "78:02:B7:E1:28:10"

async def main():
    print(f"[{MAC_ADDRESS}] Cihaza bağlanılıyor...")
    try:
        async with BleakClient(MAC_ADDRESS, timeout=15.0) as client:
            print("Bağlandı! Eşleştirme (Pairing) başlatılıyor...")
            # Bleak ile programatik eşleştirme
            paired = await client.pair()
            if paired:
                print("Eşleştirme BAŞARILI! Artık şifreli kanalları kullanabiliriz.")
            else:
                print("Eşleştirme BAŞARISIZ veya zaten eşleştirilmiş olabilir.")
                
            # fd04 için notify deneyelim ki encrypt olup olmadığını görelim
            try:
                print("fd04 kanalına abone olunuyor (Şifreleme testi)...")
                await client.start_notify("0000fd04-0000-1000-8000-00805f9b34fb", lambda sender, data: print(f"Notify: {data}"))
                print("ABONELİK BAŞARILI! Şifreleme katmanı aşıldı.")
                await client.stop_notify("0000fd04-0000-1000-8000-00805f9b34fb")
            except Exception as e:
                print(f"Abonelik hatası: {e}")
                
    except Exception as e:
        print(f"Bağlantı hatası: {e}")

if __name__ == "__main__":
    asyncio.run(main())
