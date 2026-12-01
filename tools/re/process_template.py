import os
from PIL import Image

def main():
    brain_dir = r"C:\Users\feaz\.gemini\antigravity\brain\8060c2dc-0110-482b-92a4-d5cc0e7a5ad5"
    filename = "premium_watch_bg_template_1780244350931.png"
    src_path = os.path.join(brain_dir, filename)
    
    if not os.path.exists(src_path):
        # Fallback search
        for f in os.listdir(brain_dir):
            if f.startswith("premium_watch_bg_template") and f.endswith(".png"):
                src_path = os.path.join(brain_dir, f)
                break
        else:
            print("Error: Background template not found.")
            return
            
    # Load and resize
    img = Image.open(src_path).convert('RGB')
    resized = img.resize((240, 280), Image.Resampling.LANCZOS)
    
    # Save as test_pattern.png for the watchface builder
    resized.save("test_pattern.png")
    print("Successfully processed template and saved as test_pattern.png!")

if __name__ == '__main__':
    main()
