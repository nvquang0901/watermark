import os
import io
import subprocess
import shutil
import fitz  # PyMuPDF
from PIL import Image, ImageDraw, ImageFont


def deep_compress_pdf(input_path, output_path, quality_level='ebook'):
    """
    Compress a PDF using Ghostscript.

    Args:
        input_path (str): Path to the original PDF.
        output_path (str): Path where the compressed PDF will be saved.
        quality_level (str): Ghostscript compression level.
            Options:
                'screen'  -> 72 dpi (lowest quality)
                'ebook'   -> 150 dpi (balanced)
                'printer' -> 300 dpi (high quality)
    """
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
        f'-sOutputFile={output_path}', input_path
    ]

    try:
        original_size = os.path.getsize(input_path)
        if original_size == 0:
            print(f"⚠️ File gốc {input_path} trống, bỏ qua.")
            return False
        subprocess.run(command, check=True, capture_output=True, text=True)
        compressed_size = os.path.getsize(output_path)
        reduction = (original_size - compressed_size) / original_size * 100
        print(f"{os.path.basename(input_path)}: reduced by {reduction:.2f}%")
        return True
    except subprocess.CalledProcessError as e:
        print(f"⚠️ Compression failed for {input_path}: {e.stderr}")
        return False


def add_watermark_to_pdf(input_pdf, output_pdf, watermark_text, angle=40, text_size=240):
    """
    Add a semi-transparent diagonal watermark text to every page of a PDF.

    Args:
        input_pdf (str): Input PDF path.
        output_pdf (str): Output PDF path.
        watermark_text (str): Text to be used as watermark.
        angle (int): Rotation angle for watermark text.
        text_size (int): Font size of watermark.
    """
    doc = fitz.open(input_pdf)

    for page in doc:
        rect = page.rect
        width, height = rect.width, rect.height

        font = ImageFont.truetype("arial.ttf", text_size)
        text_width, text_height = font.getbbox(watermark_text)[2:]
        img_size = int(max(width, height) * 1.5)
        img = Image.new("RGBA", (img_size, img_size), (255, 255, 255, 0))
        draw = ImageDraw.Draw(img)

        draw.text(
            ((img_size - text_width) / 2, (img_size - text_height) / 2),
            watermark_text,
            fill=(180, 180, 180, 90),
            font=font
        )

        img = img.rotate(angle, expand=True)
        img_bytes = io.BytesIO()
        img.save(img_bytes, format="PNG")
        img_bytes.seek(0)

        img_rect = fitz.Rect(0, 0, width, height)
        page.insert_image(img_rect, stream=img_bytes, overlay=True, keep_proportion=False)

    doc.save(output_pdf)
    doc.close()


def rasterize_pdf(input_pdf, output_pdf, dpi=72):
    """
    Convert each page of a PDF into an image, then merge them back to a new PDF.
    This effectively flattens text — making it non-selectable and blurred.

    Args:
        input_pdf (str): Path to source PDF.
        output_pdf (str): Path to save rasterized PDF.
        dpi (int): Resolution for rasterization. Lower = smaller file, blurrier text.
    """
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
    #print(f"✅ Rasterized PDF (DPI={dpi}) → {output_pdf}")
    doc.close()
    new_doc.close()


def create_preview_pdf(input_pdf, output_pdf, watermark_text, quality_level='screen', dpi=60, angle=40, text_size=240):
    """
    Create a preview version of a PDF:
    1. Compress
    2. Add watermark
    3. Rasterize (to blur text)
    """
    base_name = os.path.splitext(output_pdf)[0]
    temp_compressed = base_name + "_compressed.pdf"
    temp_watermarked = base_name + "_watermark.pdf"
    temp_rasterized = base_name + "_raster.pdf"

    if not deep_compress_pdf(input_pdf, temp_compressed, quality_level):
        return

    add_watermark_to_pdf(temp_compressed, temp_watermarked, watermark_text, angle=angle, text_size=text_size)
    rasterize_pdf(temp_watermarked, temp_rasterized, dpi=dpi)

    if os.path.exists(output_pdf):
        os.remove(output_pdf)
    os.replace(temp_rasterized, output_pdf)

    for f in [temp_compressed, temp_watermarked]:
        if os.path.exists(f):
            os.remove(f)

    print(f"🎉 Preview created: {output_pdf}")


def process_folder_watermark_and_resize(input_folder, output_folder, watermark_text="NXBGD", quality_level="screen", dpi=60, angle=40, text_size=240):
    """
    Recursively process a folder of PDFs.
    Maintain folder structure in the output directory.
    """
    for root, dirs, files in os.walk(input_folder):
        for file in files:
            if not file.lower().endswith(".pdf"):
                continue

            input_path = os.path.join(root, file)
            relative_path = os.path.relpath(input_path, input_folder)
            output_path = os.path.join(output_folder, relative_path)

            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            print(f"\n-Processing: {relative_path}")
            create_preview_pdf(
                input_path, output_path,
                watermark_text=watermark_text,
                quality_level=quality_level,
                dpi=dpi,
                angle=angle,
                text_size=text_size
            )

    print(f"\nAll done! Previews saved to: {output_folder}")

def process_single_pdf(input_pdf, output_pdf,
                       watermark_text="NXBGD",
                       quality_level="screen",
                       dpi=60,
                       angle=40,
                       text_size=240):
    """
    Process a single PDF file:
    Compress -> Watermark -> Rasterize
    """
    os.makedirs(os.path.dirname(output_pdf), exist_ok=True)

    print(f"\n-Processing single PDF: {os.path.basename(input_pdf)}")

    create_preview_pdf(
        input_pdf=input_pdf,
        output_pdf=output_pdf,
        watermark_text=watermark_text,
        quality_level=quality_level,
        dpi=dpi,
        angle=angle,
        text_size=text_size
    )

if __name__ == "__main__":
    input_path = r"E:\QuangNV\process_watermark\extracted_pages\lesson1 (1).pdf"
    output_base = r"E:\QuangNV\process_watermark\extracted_pages\lesson1_htlt.pdf"

    watermark_text = "NXBGD"
    quality_level = "screen"
    dpi = 72
    angle = 40
    text_size = 240

    if os.path.isfile(input_path) and input_path.lower().endswith(".pdf"):
        output_pdf = os.path.join(
            output_base,
            os.path.basename(input_path)
        )

        process_single_pdf(
            input_pdf=input_path,
            output_pdf=output_pdf,
            watermark_text=watermark_text,
            quality_level=quality_level,
            dpi=dpi,
            angle=angle,
            text_size=text_size
        )

    elif os.path.isdir(input_path):
        process_folder_watermark_and_resize(
            input_folder=input_path,
            output_folder=output_base,
            watermark_text=watermark_text,
            quality_level=quality_level,
            dpi=dpi,
            angle=angle,
            text_size=text_size
        )

    else:
        print("❌ Input path không hợp lệ (không phải file PDF hoặc folder)")
