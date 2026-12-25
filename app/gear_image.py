"""补装卡片用的“击杀详情”缩略条：把击杀者和死者各 10 个位置的装备图标拼成一张很扁的 PNG（纯 Python，不依赖 Pillow）。

官方渲染接口给的是 64×64 的 PNG（RGBA，8 位，非交错）；这里解码后 2×2 取平均缩成 32×32，
按 5 列 × 2 行摆好（头盔/衣服/鞋子/主手/副手，披风/背包/坐骑/药水/食物），左边击杀者、右边死者，
补装范围内的格子描红框，每个图标下面用 3×5 点阵字写“T6.3”，数量>1 的在图标右下角写数量。
任何一步出错都抛异常，由调用方退回别的显示方式。
"""
import struct
import zlib

SLOT_GRID = (('Head', 'Armor', 'Shoes', 'MainHand', 'OffHand'), ('Cape', 'Bag', 'Mount', 'Potion', 'Food'))
ICON = 32
CELL_W = 34
CELL_H = 46
GAP = 14
BG = (228, 228, 233, 255)
EMPTY = (240, 240, 243, 255)
MARK = (199, 84, 101, 255)
TEXT = (60, 60, 70, 255)

FONT = {
    'T': ('111', '010', '010', '010', '010'),
    '.': ('000', '000', '000', '000', '010'),
    '0': ('111', '101', '101', '101', '111'),
    '1': ('010', '110', '010', '010', '111'),
    '2': ('111', '001', '111', '100', '111'),
    '3': ('111', '001', '111', '001', '111'),
    '4': ('101', '101', '111', '001', '001'),
    '5': ('111', '100', '111', '001', '111'),
    '6': ('111', '100', '111', '101', '111'),
    '7': ('111', '001', '010', '010', '010'),
    '8': ('111', '101', '111', '101', '111'),
    '9': ('111', '101', '111', '001', '111'),
}


def decode_png(data):
    """返回 (宽, 高, RGBA 字节)。只支持 8 位、非交错的 RGB / RGBA / 调色板。"""
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('不是 PNG')
    pos, idat, plte, trns, header = 8, [], None, None, None
    while pos + 8 <= len(data):
        length = struct.unpack('>I', data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b'IHDR':
            header = struct.unpack('>IIBBBBB', body)
        elif kind == b'PLTE':
            plte = body
        elif kind == b'tRNS':
            trns = body
        elif kind == b'IDAT':
            idat.append(body)
        elif kind == b'IEND':
            break
    if not header:
        raise ValueError('缺少 IHDR')
    width, height, depth, ctype, _, _, interlace = header
    if depth != 8 or interlace != 0 or ctype not in (2, 3, 6) or width > 512 or height > 512:
        raise ValueError('不支持的 PNG 格式')
    bpp = {2: 3, 3: 1, 6: 4}[ctype]
    stride = width * bpp
    raw = zlib.decompress(b''.join(idat))
    if len(raw) < height * (stride + 1):
        raise ValueError('PNG 数据不完整')
    rows, previous, p = [], bytearray(stride), 0
    for _ in range(height):
        kind = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        if kind == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif kind == 2:
            for i in range(stride):
                line[i] = (line[i] + previous[i]) & 255
        elif kind == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + previous[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = previous[i]
                c = previous[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                predictor = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + predictor) & 255
        elif kind != 0:
            raise ValueError('未知的 PNG 滤镜')
        rows.append(line)
        previous = line
    out = bytearray(width * height * 4)
    for y, line in enumerate(rows):
        base = y * width * 4
        if ctype == 6:
            out[base:base + width * 4] = line
        elif ctype == 2:
            for x in range(width):
                out[base + x * 4:base + x * 4 + 3] = line[x * 3:x * 3 + 3]
                out[base + x * 4 + 3] = 255
        else:
            for x in range(width):
                index = line[x]
                out[base + x * 4:base + x * 4 + 3] = plte[index * 3:index * 3 + 3]
                out[base + x * 4 + 3] = trns[index] if trns and index < len(trns) else 255
    return width, height, bytes(out)


def half_size(width, height, rgba):
    """2×2 取平均缩小一半（64→32）。"""
    w2, h2 = width // 2, height // 2
    out = bytearray(w2 * h2 * 4)
    for y in range(h2):
        for x in range(w2):
            total = [0, 0, 0, 0]
            for dy in (0, 1):
                for dx in (0, 1):
                    i = ((y * 2 + dy) * width + x * 2 + dx) * 4
                    a = rgba[i + 3]
                    total[0] += rgba[i] * a
                    total[1] += rgba[i + 1] * a
                    total[2] += rgba[i + 2] * a
                    total[3] += a
            o = (y * w2 + x) * 4
            if total[3]:
                out[o] = total[0] // total[3]
                out[o + 1] = total[1] // total[3]
                out[o + 2] = total[2] // total[3]
            out[o + 3] = total[3] // 4
    return w2, h2, bytes(out)


def encode_png(width, height, rgba):
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)
        raw += rgba[y * stride:(y + 1) * stride]

    def chunk(kind, body):
        crc = zlib.crc32(kind + body) & 0xffffffff
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', crc)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes(raw), 9)) + chunk(b'IEND', b'')


class Canvas:
    def __init__(self, width, height):
        self.w, self.h = width, height
        self.px = bytearray(width * height * 4)

    def rect(self, x, y, w, h, color):
        for yy in range(max(0, y), min(self.h, y + h)):
            row = (yy * self.w + max(0, x)) * 4
            for xx in range(max(0, x), min(self.w, x + w)):
                self.px[row:row + 4] = bytes(color)
                row += 4

    def border(self, x, y, w, h, color, t=2):
        self.rect(x, y, w, t, color)
        self.rect(x, y + h - t, w, t, color)
        self.rect(x, y, t, h, color)
        self.rect(x + w - t, y, t, h, color)

    def blit(self, x, y, width, height, rgba):
        for sy in range(height):
            yy = y + sy
            if not 0 <= yy < self.h:
                continue
            for sx in range(width):
                xx = x + sx
                if not 0 <= xx < self.w:
                    continue
                i = (sy * width + sx) * 4
                a = rgba[i + 3]
                if not a:
                    continue
                o = (yy * self.w + xx) * 4
                if a == 255:
                    self.px[o:o + 4] = rgba[i:i + 4]
                else:
                    inv = 255 - a
                    for k in range(3):
                        self.px[o + k] = (rgba[i + k] * a + self.px[o + k] * inv) // 255
                    self.px[o + 3] = 255

    def text(self, x, y, value, scale=2, color=TEXT):
        for ch in str(value):
            glyph = FONT.get(ch)
            if glyph:
                for gy, line in enumerate(glyph):
                    for gx, bit in enumerate(line):
                        if bit == '1':
                            self.rect(x + gx * scale, y + gy * scale, scale, scale, color)
            x += 4 * scale


def text_width(value, scale=2):
    return 4 * scale * len(str(value)) - scale


def strip_size():
    cols = len(SLOT_GRID[0])
    side = cols * CELL_W
    return side * 2 + GAP, len(SLOT_GRID) * CELL_H


def compose(killer, victim, marks, icons):
    """killer / victim: {位置: {'type','tier','ench','count'}}；marks: 要描红框的位置；icons: {type: (w,h,rgba)} 已经是 32×32。"""
    width, height = strip_size()
    canvas = Canvas(width, height)
    side = len(SLOT_GRID[0]) * CELL_W
    for index, (items, red) in enumerate(((killer, False), (victim, True))):
        left = index * (side + GAP)
        for r, row in enumerate(SLOT_GRID):
            for c, slot in enumerate(row):
                x, y = left + c * CELL_W, r * CELL_H
                item = items.get(slot)
                if not item:
                    canvas.rect(x + 1, y + 1, CELL_W - 2, CELL_H - 2, EMPTY)
                    continue
                canvas.rect(x + 1, y + 1, CELL_W - 2, CELL_H - 2, BG)
                icon = icons.get(item['type'])
                if icon:
                    canvas.blit(x + 1, y + 1, icon[0], icon[1], icon[2])
                label = 'T%d.%d' % (item['tier'], item['ench'])
                canvas.text(x + 1 + (CELL_W - 2 - text_width(label)) // 2, y + ICON + 4, label)
                if item.get('count', 1) > 1:
                    count = str(min(item['count'], 99))
                    cw = text_width(count, 1) + 4
                    canvas.rect(x + CELL_W - 2 - cw, y + ICON - 8, cw, 8, (20, 20, 20, 255))
                    canvas.text(x + CELL_W - cw, y + ICON - 7, count, 1, (255, 255, 255, 255))
                if red and slot in marks:
                    canvas.border(x, y, CELL_W, CELL_H, MARK, 2)
    return encode_png(width, height, bytes(canvas.px))
