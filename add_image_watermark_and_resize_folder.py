import os
import io
import subprocess
import shutil
import fitz  # PyMuPDF
from PIL import Image


# =========================
# 1. COMPRESS PDF
# =========================
def deep_compress_pdf(input_path, output_path, quality_level='ebook'):
    gs_command = shutil.which("gs") or shutil.which("gswin64c") or shutil.which("gswin32c")
    if not gs_command:
        print("❌ Ghostscript is not installed or not in PATH.")
        return False

    command = [
        gs_command,
        '-sDEVICE=pdfwrite',
        '-dCompatibilityLevel=1.4',
        f'-dPDFSETTINGS=/{quality_level}',
        '-dNOPAUSE', '-dQUIET', '-dBATCH',
        '-dColorImageDownsampleType=/Bicubic',
        '-dColorImageResolution=150',
        '-dGrayImageDownsampleType=/Bicubic',
        '-dGrayImageResolution=150',
        f'-sOutputFile={output_path}',
        input_path
    ]

    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
        return True
    except subprocess.CalledProcessError as e:
        print(f"⚠️ Compression failed: {e.stderr}")
        return False


# =========================
# 2. ADD IMAGE WATERMARK (AUTO PORTRAIT)
# =========================
def add_image_watermark_to_pdf(
    input_pdf,
    output_pdf,
    watermark_image_path,
    scale=0.45,      # 👈 giảm size
    opacity=0.12
):
    doc = fitz.open(input_pdf)
    base_img = Image.open(watermark_image_path).convert("RGBA")

    for page in doc:
        page_rect = page.rect
        page_w, page_h = page_rect.width, page_rect.height

        # 1️⃣ Ép watermark là "dọc logic" (không rotate)
        wm = base_img
        if wm.width > wm.height:
            wm = wm.transpose(Image.ROTATE_90)

        # 2️⃣ Resize theo chiều CAO nhưng GIỚI HẠN
        target_h = int(page_h * scale)
        ratio = target_h / wm.height
        target_w = int(wm.width * ratio)
        wm = wm.resize((target_w, target_h), Image.LANCZOS)

        # 3️⃣ Opacity
        alpha = wm.split()[3].point(lambda p: int(p * opacity))
        wm.putalpha(alpha)

        # 4️⃣ Bytes
        buf = io.BytesIO()
        wm.save(buf, format="PNG")
        buf.seek(0)

        # 5️⃣ Rect trung tâm (KHÔNG rotate)
        x0 = (page_w - target_w) / 2
        y0 = (page_h - target_h) / 2
        rect = fitz.Rect(x0, y0, x0 + target_w, y0 + target_h)

        # 6️⃣ INSERT + MATRIX XOAY NỘI BỘ
        page.insert_image(
            rect,
            stream=buf,
            overlay=True,
            keep_proportion=True,
            rotate=-90   # 🔥 CHÌA KHÓA DUY NHẤT
        )

    doc.save(output_pdf)
    doc.close()


# =========================
# 3. RASTERIZE PDF
# =========================
def rasterize_pdf(input_pdf, output_pdf, dpi=72):
    doc = fitz.open(input_pdf)
    new_doc = fitz.open()

    zoom = dpi / 72
    matrix = fitz.Matrix(zoom, zoom)

    for page in doc:
        pix = page.get_pixmap(matrix=matrix)
        img_pdf = fitz.open()
        img_pdf.insert_page(-1, width=pix.width, height=pix.height)
        img_pdf[0].insert_image(img_pdf[0].rect, pixmap=pix)
        new_doc.insert_pdf(img_pdf)

    new_doc.save(output_pdf, deflate=True)
    doc.close()
    new_doc.close()


# =========================
# 4. PREVIEW PIPELINE
# =========================
def create_preview_pdf(
    input_pdf,
    output_pdf,
    watermark_image,
    quality_level='screen',
    dpi=60,
    scale=0.6,
    opacity=0.15
):
    base = os.path.splitext(output_pdf)[0]
    temp_compressed = base + "_compressed.pdf"
    temp_watermarked = base + "_watermark.pdf"
    temp_rasterized = base + "_raster.pdf"

    if not deep_compress_pdf(input_pdf, temp_compressed, quality_level):
        return

    add_image_watermark_to_pdf(
        temp_compressed,
        temp_watermarked,
        watermark_image,
        scale=scale,
        opacity=opacity
    )

    rasterize_pdf(temp_watermarked, temp_rasterized, dpi=dpi)

    os.replace(temp_rasterized, output_pdf)

    for f in [temp_compressed, temp_watermarked]:
        if os.path.exists(f):
            os.remove(f)

    print(f"✅ Preview created: {output_pdf}")


# =========================
# 5. PROCESS FOLDER
# =========================
def process_folder_watermark_and_resize(
    input_folder,
    output_folder,
    watermark_image,
    quality_level="screen",
    dpi=60,
    scale=0.6,
    opacity=0.15
):
    for root, _, files in os.walk(input_folder):
        for file in files:
            if not file.lower().endswith(".pdf"):
                continue

            input_path = os.path.join(root, file)
            relative = os.path.relpath(input_path, input_folder)
            output_path = os.path.join(output_folder, relative)

            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            print(f"\n▶ Processing: {relative}")

            create_preview_pdf(
                input_path,
                output_path,
                watermark_image,
                quality_level,
                dpi,
                scale,
                opacity
            )

    print(f"\n🎉 All done! Output: {output_folder}")


# =========================
# 6. MAIN
# =========================
if __name__ == "__main__":
    input_dir = r"E:\QuangNV\process_watermark\dataset\ttnt\TH"
    output_dir = r"E:\QuangNV\process_watermark\dataset\ttnt\TH_processed"
    watermark_image = r"E:\QuangNV\process_watermark\logo_nxbgd.png"

    process_folder_watermark_and_resize(
        input_dir,
        output_dir,
        watermark_image=watermark_image,
        quality_level="screen",
        dpi=72,
        scale=0.45,
        opacity=0.23
    )
