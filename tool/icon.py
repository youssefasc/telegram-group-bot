"""أيقونة مؤقتة: ميزان نحاسي على أخضر."""
from PIL import Image, ImageDraw
def draw(bg, scale):
    S = 2048; im = Image.new("RGBA", (S, S), bg); d = ImageDraw.Draw(im); g = (227, 194, 122, 255)
    P = lambda x, y: (S/2 + (x-512)*2*scale, S/2 + (y-512)*2*scale); w = lambda v: int(v*2*scale)
    d.line([P(512, 270), P(512, 730)], fill=g, width=w(34)); d.line([P(270, 330), P(754, 330)], fill=g, width=w(30))
    x, y = P(512, 262); r = 34*2*scale; d.ellipse([x-r, y-r, x+r, y+r], fill=g)
    d.rounded_rectangle([*P(390, 716), *P(634, 756)], radius=w(20), fill=g)
    for cx in (290, 734):
        for dx in (-88, 88): d.line([P(cx, 330), P(cx+dx, 545)], fill=g, width=w(14))
        a, b = P(cx-108, 440), P(cx+108, 656); d.pieslice([*a, *b], 0, 180, fill=g)
    return im.resize((1024, 1024), Image.LANCZOS)
draw((23, 64, 47, 255), 1.05).save("assets/icon.png"); draw((0, 0, 0, 0), .72).save("assets/icon_fg.png")
