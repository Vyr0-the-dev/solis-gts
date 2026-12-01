from PIL import Image, ImageDraw

def main():
    # 1. Load the original preview image (bezel + background), stored plain row-by-row
    orig_preview = Image.open("Minimalist_correct_extracted/type000A.png").convert('RGB')

    # 2. Load our custom watch face background (240x280, from project root)
    bg_path = "test_pattern.png"
    import os
    if not os.path.exists(bg_path):
        # Fallback: use the Minimalist background (plain black)
        bg_path = "Minimalist_correct_extracted/type0011.png"
    watchface = Image.open(bg_path).convert('RGB')

    # 3. Scale the watch face down to fit the screen area inside the bezel (200x233)
    scaled_wf = watchface.resize((200, 233), Image.Resampling.LANCZOS)

    # 4. Create a rounded rectangle mask for the screen area
    mask = Image.new('L', (200, 233), 0)
    from PIL import ImageDraw as _IDraw
    draw_mask = _IDraw.Draw(mask)
    draw_mask.rounded_rectangle([0, 0, 200, 233], radius=35, fill=255)

    # 5. Paste the scaled watch face onto the preview at (20, 23) using the mask
    preview = orig_preview.copy()
    preview.paste(scaled_wf, (20, 23), mask)

    # 6. Draw sample time text for visual verification
    draw_text = ImageDraw.Draw(preview)
    draw_text.text((105, 100), "12:00", fill=(255, 255, 255))

    # 7. Save — this IS the gallery preview image stored in the binary (no shift applied)
    preview.save("preview_custom_centered.png")
    print("Saved preview_custom_centered.png")

if __name__ == '__main__':
    main()
