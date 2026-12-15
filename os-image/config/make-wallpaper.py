#!/usr/bin/env python3
"""Gera o wallpaper predefinido do C_A OS (fase 4).

O PNG final nao entra no git (publicacao snapshot e so texto):
este script corre no build da imagem (chroot-setup.sh) e compoe
/usr/share/cao/wallpaper.png — fundo laranja Liquid Glass, skin do
Cao_Atrevido a dizer "Ola!" num balao de fala.

A skin (render pequeno, 300x600) vai embutida em base64 para o
repositorio ficar so com ficheiros de texto.
"""
import base64
import io
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

SKIN_PNG_B64 = """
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
kCFYQIZgARmCBWQIFpAhWECGYAEZggVkCBaQIVhAhmABGYIFZAgWkCFYQIZgARmCBWQIFpAhWECG
YAEZggVkCBaQIVhAhmABGYIFZAgWkCFYQIZgARmCBWQIFpAhWECGYAEZggVkCBaQIVhAhmABGYIF
ZAgWkCFYQIZgARmCBWQIFpAhWECGYAEZggVkCBaQIVhAhmABGYIFZAgWkCFYQIZgARmCBWQIFpAh
WECGYAEZggVkCBaQIVhAhmABGYIFZAgWkCFYQIZgARmCBWQIFpAhWECGYAEZggVkCBaQIVhAhmAB
GYIFZAgWkCFYQIZgARmCBWQIFpAhWECGYAEZggVkCBaQIVhAhmABGYIFZAgWkCFYQIZgARmCBWQI
FpAhWECGYAEZggVkCBaQIVhAhmABGYIFZAgWkCFYQIZgARmCBWQIFpAhWECGYAEZggVkCBaQIVhA
hmABGYIFZAgWkCFYQIZgARmCBWQIFpAhWECGYAEZggVkCBaQIVhAhmABGYIFZAgWkLExe4GShzcv
HM/egfVz5c4Tv8MlubCADMECMgQLyBAsIEOwgAzBAjIEC8gQLCBDsIAMwQIyBAvIECwgQ7CADMEC
MgQLyBAsIEOwgAzBAjI2Zy9Q8vIP789egbX08ewFMlxYQIZgARmCBWQIFpAhWECGYAEZggVkCBaQ
IVhAhmABGYIFZAgWkCFYQIZgARmCBWQIFpAhWECGYAEZggVkCBaQIVhAhmABGYIFZAgWkCFYQIZg
ARmCBWQIFpAhWECGYAEZggVkCBaQIVhAhmABGYIFZAgWkCFYQIZgARmCBWQIFpAhWECGYAEZggVk
CBaQIVhAhmABGYIFZAgWkCFYQIZgARmCBWQIFpAhWECGYAEZggVk/BUAAP//QotuH5IJ9yUAAAAA
SUVORK5CYII=
"""

W, H = 1920, 1200


def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for path in ("/usr/share/fonts/truetype/dejavu/" + name, name):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "wallpaper.png"
    img = Image.new("RGB", (W, H), (43, 20, 5))
    # Bolhas laranja desfocadas (Liquid Glass de fundo).
    blobs = Image.new("RGB", (W, H), (43, 20, 5))
    d = ImageDraw.Draw(blobs)
    for (x, y, r, col) in [
            (1500, 150, 780, (150, 72, 8)), (250, 1050, 700, (120, 58, 10)),
            (960, 620, 560, (105, 48, 6)), (1750, 1000, 520, (70, 32, 4)),
            (150, 250, 480, (88, 42, 8))]:
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    img = Image.blend(img, blobs.filter(ImageFilter.GaussianBlur(180)), 0.92)
    d = ImageDraw.Draw(img, "RGBA")

    # Skin do Cao_Atrevido, centrada, pixel-art nitida.
    skin = Image.open(io.BytesIO(base64.b64decode(SKIN_PNG_B64))).convert("RGBA")
    skin_h = 760
    skin_w = int(skin.width * skin_h / skin.height)
    skin = skin.resize((skin_w, skin_h), Image.NEAREST)
    sx, sy = (W - skin_w) // 2, 300
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    shadow.paste((0, 0, 0, 140), (sx + 18, sy + 18), skin)
    img.paste(Image.alpha_composite(img.convert("RGBA"),
              shadow.filter(ImageFilter.GaussianBlur(18))).convert("RGB"), (0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    img.paste(skin, (sx, sy), skin)
    d = ImageDraw.Draw(img, "RGBA")

    # Balao de fala "Ola!".
    bx0, by0, bx1, by1 = sx + skin_w + 55, 185, sx + skin_w + 355, 300
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=42, fill=(255, 255, 255))
    d.polygon([(bx0 + 28, by1 - 6), (bx0 - 8, by1 + 52), (bx0 + 95, by1 - 6)],
              fill=(255, 255, 255))
    d.text(((bx0 + bx1) // 2, (by0 + by1) // 2), "Olá!",
           font=font(64, bold=True), fill=(43, 20, 5), anchor="mm")

    # Plataforma de vidro sob os pes + saudacao.
    d.rounded_rectangle([575, 1032, 1345, 1086], radius=27,
                        fill=(30, 14, 3, 150), outline=(255, 214, 170), width=2)
    d.text((W // 2, 1148), "Olá, Cao_Atrevido",
           font=font(34), fill=(255, 255, 255), anchor="mm")
    img.save(out, "PNG")
    print("wallpaper:", out, img.size)


if __name__ == "__main__":
    main()
