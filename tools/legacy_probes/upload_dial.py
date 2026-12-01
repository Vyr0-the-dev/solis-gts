import sys

from watchface_studio import MAC, upload_dial_async

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python upload_dial.py <path_to_dial.bin> [mac]")
    else:
        import asyncio
        mac = sys.argv[2] if len(sys.argv) > 2 else MAC
        asyncio.run(upload_dial_async(sys.argv[1], mac))
