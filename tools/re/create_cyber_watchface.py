import os
from PIL import Image, ImageDraw, ImageFilter

def main():
    # 1. Find the generated background image
    brain_dir = r"C:\Users\feaz\.gemini\antigravity\brain\8060c2dc-0110-482b-92a4-d5cc0e7a5ad5"
    filename = "premium_watch_bg_1780244213581.png"
    src_path = os.path.join(brain_dir, filename)
    
    if not os.path.exists(src_path):
        print(f"Error: {src_path} not found.")
        # Fallback to scanning the directory for any png that starts with premium_watch_bg
        for f in os.listdir(brain_dir):
            if f.startswith("premium_watch_bg") and f.endswith(".png"):
                src_path = os.path.join(brain_dir, f)
                print(f"Found fallback: {src_path}")
                break
        else:
            print("No premium watch background found.")
            return

    # 2. Load the image
    img = Image.open(src_path)
    
    # The image is 1024x1024. The watch screen is in the center.
    # Let's crop the screen area (approx. 660x660 centered at 512, 512)
    # This excludes the watch physical case/bezel/buttons.
    crop_size = 650
    left = 512 - crop_size // 2
    top = 512 - crop_size // 2
    right = 512 + crop_size // 2
    bottom = 512 + crop_size // 2
    
    screen_crop = img.crop((left, top, right, bottom))
    
    # 3. Resize to 240x280 (smartwatch resolution)
    bg = screen_crop.resize((240, 280), Image.Resampling.LANCZOS)
    
    # 4. Draw a dark display panel to cover the pre-rendered time "21:38"
    # Live time digits from UTE SDK are drawn:
    # Hours: pos=(40, 103), size=32x47
    # Colon: pos=(104, 103), size=32x47 (or standard)
    # Minutes: pos=(135, 103), size=32x47
    # So the total time area spans from X=40 to X=199, and Y=103 to Y=150.
    # Let's draw a nice dark pill-shaped or rounded rectangle box covering X=35 to X=205, Y=95 to Y=155.
    draw = ImageDraw.Draw(bg)
    
    # Draw dark translucent glass panel
    panel_box = [32, 98, 208, 155]
    
    # Create a separate layer for glassmorphism effect (blur + translucent fill)
    glass = Image.new('RGBA', bg.size, (0,0,0,0))
    glass_draw = ImageDraw.Draw(glass)
    # Dark panel fill with 100% opacity (255) to hide the pre-rendered numbers fully
    glass_draw.rounded_rectangle(panel_box, radius=12, fill=(10, 16, 26, 255), outline=(0, 255, 255, 100), width=1)
    
    # Merge glass panel onto the background
    bg = Image.alpha_composite(bg.convert('RGBA'), glass).convert('RGB')
    
    # 5. Let's also cover the static date "WED 12 OCT" on the left if we want the watch's live date,
    # or keep it as cool futuristic design. Let's keep it since it adds detail, or cover it if needed.
    # Actually, the background looks extremely premium!
    
    # Save as test_pattern.png (which is the input to our watchface builder)
    bg.save("test_pattern.png")
    print("Successfully created test_pattern.png from the premium background!")

if __name__ == '__main__':
    main()
