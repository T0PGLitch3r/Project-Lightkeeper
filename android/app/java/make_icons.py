"""make_icons.py: the pictures of the app, from launcher/assets/lightkeeper.svg (needs cairosvg)"""
import os, re
import cairosvg
HERE = os.path.dirname(os.path.abspath(__file__))
svg = open(os.path.join(HERE, "..", "..", "..", "launcher", "assets", "lightkeeper.svg"), encoding="utf-8").read()


def save(text, size, *name):
    path = os.path.join(HERE, "res", *name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cairosvg.svg2png(bytestring=text.encode(), write_to=path, output_width=size, output_height=size)


save(svg, 512, "drawable-nodpi", "tile.png")
save(svg, 192, "mipmap-xxxhdpi", "icon.png")
# Android cuts its own shape out of the middle two thirds: the same picture without the corners, with more around it
wide = svg.replace(' clip-path="url(#tile)"', "")
wide = re.sub(r'<rect x="9.5".*?/>', "", wide).replace('viewBox="0 0 256 256"', 'viewBox="-40 -48 336 336"')
wide = wide.replace('<rect width="256" height="256" fill="url(#sky)"/>', '<rect x="-40" y="-48" width="336" height="336" fill="#ffdf9e"/><rect x="-40" y="-48" width="336" height="304" fill="url(#sky)"/>')
wide = wide.replace('<rect width="256" height="256" fill="url(#dawn)"/>', '<rect x="-40" y="-48" width="336" height="336" fill="url(#dawn)"/>')
wide = wide.replace("M0 226 Q128 196 256 226 V256 H0Z", "M-40 235 Q128 188 296 235 V288 H-40Z").replace("M0 226 Q128 196 256 226", "M-40 235 Q128 188 296 235")
wide = wide.replace("-10,44 -10,132", "-46,33 -46,143").replace("266,44 266,132", "302,33 302,143")
save(wide, 432, "mipmap-xxxhdpi", "scene.png")
