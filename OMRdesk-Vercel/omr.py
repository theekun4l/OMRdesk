"""Scan preparation, bubble grid detection and example OMR forms."""

from io import BytesIO
import math
import random

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps, UnidentifiedImageError

MAX_PIXELS = 36_000_000


def read_scan(file):
    try:
        with Image.open(file, formats=['JPEG', 'PNG', 'WEBP', 'BMP']) as im:
            if im.width * im.height > MAX_PIXELS or min(im.size) < 80:
                raise ValueError("Use an image of at least 80 × 80 and at most 36 megapixels.")
            im.thumbnail((3200, 4000))
            im = ImageOps.exif_transpose(im)
            if 'A' in im.getbands() or 'transparency' in im.info:
                bg = Image.new('RGB', im.size, 'white')
                bg.paste(im, mask=im.convert('RGBA').getchannel('A'))
                return bg
            return im.convert('RGB')
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as ex:
        raise ValueError("Cannot read this scan. Choose a JPG, PNG, BMP or WebP image.") from ex


def jpeg(im, thumb=False):
    if thumb:
        im = im.copy()
        im.thumbnail((130, 160))
    out = BytesIO()
    im.save(out, 'JPEG', quality=85 if thumb else 94)
    return out.getvalue()


def detect(im, n, options):
    """Return normalized rectangular grids, in column-major order, or ask for setup."""
    small = im.convert('L')
    small.thumbnail((1900, 2600))
    w, h = small.size
    gray = np.asarray(small)
    binary = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY_INV, 31, 12)
    contours = cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]
    circles = []
    for c in contours:
        x, y, a, b = cv2.boundingRect(c)
        if not (max(7, min(w, h) / 180) <= a <= w / options and .78 < a / b < 1.28):
            continue
        area = cv2.contourArea(c)
        perimeter = cv2.arcLength(c, True)
        if .57 < area / (a * b) < .9 and 4 * math.pi * area / perimeter**2 > .68:
            circles.append((x + a / 2, y + b / 2, (a + b) / 2))
    if not circles or len(circles) > 15000:
        return []
    # Try the most common bubble diameters. Ignore inner rings at the same position.
    pts = np.array(circles)
    sizes = np.log(pts[:, 2])
    counts, edges = np.histogram(sizes, bins=np.arange(1.8, 8.6, .16))
    for i in np.argsort(-counts)[:5]:
        if not counts[i]:
            break
        d = math.exp(edges[i] + .08)
        candidates = pts[abs(sizes - math.log(d)) < .22].tolist()
        rows = []
        for x, y, diameter in sorted(candidates, key=lambda p: p[1]):
            if not rows or abs(y - rows[-1][0][1]) > .54 * d:
                rows.append([])
            rows[-1].append((x, y, diameter))
        groups = []
        for row in rows:
            unique = []
            for point in sorted(row):
                if not unique or point[0] - unique[-1][0] > .55 * d:
                    unique.append(point)
                elif point[2] > unique[-1][2]:
                    unique[-1] = point
            j = 0
            while j + options <= len(unique):
                segment = unique[j:j + options]
                gaps = np.diff([p[0] for p in segment])
                if gaps.min() > .92*d and gaps.max() < min(4*d, gaps.min()*1.27):
                    groups.append((segment[0][0], segment[-1][0],
                                   float(np.mean([p[1] for p in segment]))))
                    j += options
                else:
                    j += 1
        columns = []
        for g in sorted(groups):
            if not columns or abs(columns[-1][0][0] - g[0]) > d * .8:
                columns.append([])
            columns[-1].append(g)
        if n >= 5:
            columns = [col for col in columns if len(col) > 1]
        if sum(map(len, columns)) != n:
            continue
        grids = []
        for col in columns:
            left, right, ys = np.array(sorted(col, key=lambda g: g[2])).T
            if len(ys) > 1 and np.diff(ys).min() < .95*d:
                break
            step = float(np.median(np.diff(ys))) if len(ys)>1 else d*1.6
            # Printed forms often leave a larger gap after every 5 or 10 questions.
            # Keep those bands out of the individual question crops.
            cuts = np.flatnonzero(abs(np.diff(ys) - step) > .24*d)+1
            x, x2 = max(0., left.min() - d*.97), min(w, right.max() + d*.97)
            for band in np.split(ys,cuts):
                if np.max(abs(band - np.linspace(band[0],band[-1],len(band)))) > .2*d:
                    sections = [[cy] for cy in band]
                else:
                    sections = [band]
                for section in sections:
                    row_h = min(step,1.8*d) if len(section)==1 else (section[-1]-section[0])/(len(section)-1)
                    y, y2 = max(0., section[0] - row_h/2), min(h, section[-1] + row_h/2)
                    grids.append(dict(x=float(x/w), y=float(y/h), w=float((x2-x)/w),
                                      h=float((y2-y)/h), rows=len(section)))
        if sum(g['rows'] for g in grids) == n:
            return grids
    return []


SAMPLE_KEY = list("BCADACDBDACBACBDABCD")


def example(seed):
    """Generate a printable, filled-in example for the guided first view."""
    rng = random.Random(seed)
    im = Image.new('RGB', (1050, 1580), (248, 247, 242))
    pen = ImageDraw.Draw(im)
    ink = (49, 53, 61)
    def font(size, bold=False):
        try:
            return ImageFont.truetype('arialbd.ttf' if bold else 'arial.ttf', size)
        except OSError:
            return ImageFont.load_default(size)
    for x in [42, 984]:
        for y in [40, 1515]:
            pen.rectangle((x, y, x+24, y+24), fill=ink)
    pen.text((525, 90), 'OMR   /   ANSWER SHEET', font=font(42, True), anchor='mm', fill=ink)
    pen.text((525, 158), f'PHYSICS     •     MOCK TEST 01     /     {seed:03}', font=font(25), anchor='mm', fill=ink)
    pen.line((120, 210, 930, 210), fill=ink, width=3)
    pen.text((525, 256), 'Fill one circle completely for each question.', font=font(25), anchor='mm', fill=ink)
    answers = "BCBD ADBDACBACBDABCD" if seed == 1 else ''.join(rng.choices("ABCD ", k=20))
    for q, value in enumerate(answers):
        cy = 336 + q*60
        pen.text((305, cy), f'{q+1:02}', font=font(24, True), anchor='mm', fill=ink)
        for k, label in enumerate('ABCD'):
            cx = 415 + k*84
            y = cy + rng.choice([-1, 0, 0, 1])
            pen.ellipse((cx-20, y-20, cx+20, y+20), outline=ink, width=2)
            pen.text((cx, y+1), label, font=font(23), anchor='mm', fill=ink)
            if label == value:
                angle = rng.uniform(-1, 1)
                for t in range(-17, 19, 2):
                    l = math.sqrt(19**2 - t*t)
                    line = []
                    for v in [-l, 0, l]:
                        dx, dy = t+rng.uniform(-1, 1), v+rng.uniform(-2, 2)
                        line.append((cx + dx*math.cos(angle) - dy*math.sin(angle),
                                     y + dy*math.cos(angle) + dx*math.sin(angle)))
                    pen.line(line, fill=(27, 46+rng.randrange(20), 107+rng.randrange(30)), width=4)
    noise = np.random.default_rng(seed).normal(0, 6.2, (1580, 1050, 1))
    im = Image.fromarray(np.clip(np.asarray(im) + noise, 0, 255).astype('uint8'))
    return im.filter(ImageFilter.GaussianBlur(.55)), [dict(x=375/1050, y=306/1580, w=332/1050, h=1200/1580, rows=20)]

