"""Original mesh, texture and sound sources for the chamber. Editor import only."""
import base64
import json
import math
import random
import struct
import wave
import zlib
from pathlib import Path


PALETTE = (
    (33, 43, 52), (64, 81, 92), (118, 137, 143), (181, 190, 182),
    (166, 115, 58), (35, 122, 128), (12, 21, 28), (98, 234, 240),
    (255, 166, 61), (241, 77, 67), (156, 100, 89), (96, 114, 94),
    (90, 142, 209), (163, 209, 250), (194, 187, 155), (210, 220, 216),
)


def png(path, size, pixel):
    def chunk(tag, data):
        body = tag + data
        return struct.pack('>I', len(data)) + body + struct.pack('>I', zlib.crc32(body))

    raw = b''.join(b'\0' + bytes(channel for x in range(size) for channel in pixel(x, y))
                   for y in range(size))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'
                     + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(raw, 8)) + chunk(b'IEND', b''))


def textures(folder):
    rng = random.Random(44)

    def finish(x, y):
        color = PALETTE[x // 64 + 4 * (y // 64)]
        edge = min(x % 64, 63 - x % 64, y % 64, 63 - y % 64)
        grain = rng.gauss(0, 2)
        wear = 13 if edge in (5, 6, 57, 58) else 0
        brushing = math.sin(y * 2.4) * 2 + math.sin(y * 0.39 + x * 0.02) * 3
        return tuple(round(max(0, min(255, c + grain + wear + brushing))) for c in color)

    png(folder / 'T_RA_Alloy.png', 256, finish)
    png(folder / 'T_RA_OpticsMask.png', 256,
        lambda x, y: (255, 255, 255) if x // 64 + 4 * (y // 64) in (7, 8, 9, 13) else (0, 0, 0))

    grids = {n: [[rng.random() for _ in range(n)] for _ in range(n)] for n in (4, 12, 37, 91)}

    def noise(u, v, n):
        u, v = u * n, v * n
        ix, iy = int(u), int(v)
        a, b = u % 1, v % 1
        a, b = a * a * (3 - 2 * a), b * b * (3 - 2 * b)
        grid = grids[n]
        lo = grid[iy % n][ix % n] * (1 - a) + grid[iy % n][(ix + 1) % n] * a
        hi = grid[(iy + 1) % n][ix % n] * (1 - a) + grid[(iy + 1) % n][(ix + 1) % n] * a
        return lo * (1 - b) + hi * b

    def concrete(x, y):
        u, v = x / 512, y / 512
        cloud = noise(u, v, 4)
        mottle = noise(u, v, 12)
        pores = noise(u, v, 91)
        v = 169 + 27 * (cloud - .5) + 22 * (mottle - .5) + 14 * (noise(u, v, 37) - .5)
        v -= 17 * max(0, (0.32 - pores) / 0.32) + 19 * max(0, (.36 - mottle) / .36)
        v += rng.gauss(0, 2)
        return tuple(round(max(0, min(255, v + tint))) for tint in (-6, -2, 2))

    png(folder / 'T_RA_Concrete.png', 512, concrete)


class Mesh:
    def __init__(self):
        self.positions = []
        self.normals = []
        self.uvs = []
        self.indices = []

    def face(self, points, swatch):
        start = len(self.positions)
        origin = points[0]
        a, b = [[p[i] - origin[i] for i in range(3)] for p in points[1:3]]
        normal = tuple(a[(i + 1) % 3] * b[(i + 2) % 3] - a[(i + 2) % 3] * b[(i + 1) % 3]
                       for i in range(3))
        length = math.hypot(*normal)
        normal = tuple(v / length for v in normal)
        u = (swatch % 4) / 4
        v = (swatch // 4) / 4
        # UE X forward, Y right, Z up. glTF uses metres and Y up.
        self.positions.extend([(x / 100, z / 100, y / 100) for x, y, z in points])
        self.normals.extend([(normal[0], normal[2], normal[1])] * len(points))
        for i in range(len(points)):
            angle = 2 * math.pi * i / len(points)
            self.uvs.append((u + .125 + .099 * math.cos(angle), v + .125 + .099 * math.sin(angle)))
        # The axis transform reflects winding.
        for i in range(1, len(points) - 1):
            self.indices.extend((start, start + i + 1, start + i))

    def shell(self, rings, swatch, edge):
        self.face(tuple(reversed(rings[0])), edge)
        for index, (lower, upper) in enumerate(zip(rings, rings[1:])):
            for i, j in enumerate(range(1, len(lower) + 1)):
                next_index = j % len(lower)
                self.face((lower[i], lower[next_index], upper[next_index], upper[i]),
                          swatch if len(rings) == 2 or index == 1 else edge)
        self.face(rings[-1], swatch)

    def case(self, center, size, swatch, edge=None, cut=3):
        x, y, z = center
        a, b, c = (v / 2 for v in size)
        cut = min(cut, a / 2, b / 2, c / 2)

        def ring(width, depth, height):
            corners = [(-width + cut, -depth), (width - cut, -depth), (width, -depth + cut),
                       (width, depth - cut), (width - cut, depth), (-width + cut, depth),
                       (-width, depth - cut), (-width, -depth + cut)]
            return [(x + u, y + v, z + height) for u, v in corners]

        self.shell((ring(a - cut * .55, b - cut * .55, -c),
                    ring(a, b, -c + cut), ring(a, b, c - cut),
                    ring(a - cut * .55, b - cut * .55, c)), swatch, swatch if edge is None else edge)

    def tube(self, center, length, radius, swatch, axis='x', sides=12, end_radius=None):
        def ring(h, r):
            corners = []
            for i in range(sides):
                angle = i * 2 * math.pi / sides
                u, v = r * math.cos(angle), r * math.sin(angle)
                point = {'x': (h, u, v), 'y': (v, h, u), 'z': (u, v, h)}[axis]
                corners.append(tuple(a + b for a, b in zip(center, point)))
            return corners

        self.shell((ring(-length / 2, radius), ring(length / 2, end_radius or radius)), swatch, swatch)

    def save(self, path):
        data, views, accessors = bytearray(), [], []

        def add(values, pack, kind, component, target, limits=False):
            data.extend(b'\0' * (-len(data) % 4))
            offset = len(data)
            for row in values:
                data.extend(struct.pack('<' + pack, *row))
            views.append(dict(buffer=0, byteOffset=offset, byteLength=len(data) - offset, target=target))
            accessor = dict(bufferView=len(views) - 1, componentType=component, count=len(values), type=kind)
            if limits:
                accessor.update(min=list(map(min, zip(*values))), max=list(map(max, zip(*values))))
            accessors.append(accessor)
            return len(accessors) - 1

        primitive = dict(attributes={
            'POSITION': add(self.positions, 'fff', 'VEC3', 5126, 34962, True),
            'NORMAL': add(self.normals, 'fff', 'VEC3', 5126, 34962),
            'TEXCOORD_0': add(self.uvs, 'ff', 'VEC2', 5126, 34962),
        }, indices=add([(i,) for i in self.indices], 'I', 'SCALAR', 5125, 34963))
        doc = dict(asset={'version': '2.0'}, scene=0, scenes=[{'nodes': [0]}],
                   nodes=[{'mesh': 0, 'name': path.stem}], meshes=[{'primitives': [primitive], 'name': path.stem}],
                   buffers=[dict(byteLength=len(data), uri='data:application/octet-stream;base64,'
                                 + base64.b64encode(data).decode('ascii'))], bufferViews=views, accessors=accessors)
        path.write_text(json.dumps(doc), encoding='utf-8')


def make_weapon():
    m = Mesh()
    m.case((0, 0, 0), (47, 21, 17), 3, 2)
    m.case((-20, 0, -8), (19, 16, 20), 0, 1)
    m.case((-31, 0, -3), (10, 23, 16), 1, 0)
    m.case((5, 0, -12), (24, 13, 9), 4, 1)
    m.case((7, 0, 9), (34, 21, 3.8), 0, 2)
    m.case((6, 0, 12), (22, 8, 2.8), 7, 5)
    for sign in (-1, 1):
        m.case((4, sign * 11, 0), (24, 2.5, 9), 1, 0)
        for x in (0, 6, 12):
            m.case((x, sign * 12.5, 1), (2, 1, 4), 7, 5)
        m.case((26, sign * 8, 0), (28, 4, 7), 2, 1)
        m.case((30, sign * 10, 1), (18, 1, 1.8), 8, 4)
    m.tube((25, 0, 0), 33, 6.5, 0)
    m.tube((35, 0, 0), 14, 8.5, 2, sides=8)
    m.tube((42, 0, 0), 4, 8, 1, sides=8)
    m.tube((44.1, 0, 0), 1, 5, 6)
    return m


def make_suit():
    m = Mesh()
    m.case((0, 0, 7), (38, 48, 47), 1, 0, 8)
    m.case((8, 0, 20), (31, 41, 28), 5, 2, 6)
    m.case((-19, 0, 14), (18, 34, 45), 0, 1, 5)
    m.case((-22, 0, 37), (8, 25, 3), 7, 5)
    m.case((3, 0, 49), (32, 33, 33), 2, 1, 7)
    m.case((17, 0, 49), (7, 29, 13), 6, 0)
    m.case((20, 0, 50), (3, 25, 5), 7, 5)
    m.case((0, 0, -19), (36, 44, 13), 4, 0)
    for sign in (-1, 1):
        m.case((6, sign * 27, 19), (23, 18, 18), 2, 1, 4)
        m.case((17, sign * 25, 4), (34, 12, 14), 0, 1)
        m.case((32, sign * 23, 8), (10, 10, 11), 4, 0)
        m.case((0, sign * 13, -38), (23, 21, 32), 1, 0, 4)
        m.case((6, sign * 13, -55), (12, 20, 14), 2, 1)
        m.case((-2, sign * 13, -68), (19, 20, 23), 0, 1)
        m.case((6, sign * 13, -82), (31, 23, 11), 0, 2)
    return m


def make_robot(kind):
    m = Mesh()
    shell, trim, optic, width, height = {
        'Patrol': (3, 4, 8, 1, 1),
        'Scout': (12, 2, 7, .78, .92),
        'Heavy': (10, 14, 9, 1.22, 1.14),
    }[kind]
    m.case((0, 0, 3), (55, 53 * width, 41), 0, 1, 6)
    m.case((0, 0, 27 * height), (64, 69 * width, 51 * height), shell, 2, 9)
    m.case((-30, 0, 28 * height), (22, 58 * width, 44), 1, 0, 7)
    m.case((27, 0, 31 * height), (14, 55 * width, 33), 6, shell, 4)
    m.case((35, 0, 34 * height), (5, 40 * width, 12), optic, trim)
    m.case((8, 0, 54 * height), (47, 55 * width, 9), 1, shell)
    m.case((-10, 0, 60 * height), (14, 35 * width, 4), optic, trim)
    for sign in (-1, 1):
        y = sign * 41 * width
        m.tube((1, y, 16), 14, 20, 0, 'y')
        m.tube((1, y + sign * 8, 16), 10, 17, trim, 'y', sides=10)
        m.tube((1, y + sign * 14, 16), 3, 9, 1, 'y', sides=8)
        m.case((-4, sign * 25 * width, -28), (34, 20, 47), 1, 0, 4)
        m.case((7, sign * 25 * width, -48), (35, 24, 28), shell, 2, 4)
        m.case((3, sign * 25 * width, -65), (34, 23, 25), 0, 1, 4)
        m.case((12, sign * 25 * width, -78), (46, 28, 14), 0, trim, 4)
        for z in (25, 34, 43):
            m.case((-42, sign * 19 * width, z), (3, 14, 3), 6, 0)
        if kind == 'Heavy':
            m.case((18, sign * 53, -8), (64, 25, 32), shell, 1, 7)
            m.case((47, sign * 54, -3), (13, 18, 12), optic, trim)
        else:
            m.case((12, y, -9), (32, 14, 24), 1, trim, 4)
            m.case((25, y, -15), (16, 10, 15), shell, 2, 3)
    antenna_height = 99 if kind == 'Scout' else 78
    m.tube((-15, -20 * width, antenna_height - 13), 28, 2, 1, 'z', sides=6)
    m.tube((-15, -20 * width, antenna_height), 5, 3.4, optic, 'z', sides=8)
    return m


def effects():
    slug = Mesh()
    slug.tube((-24, 0, 0), 56, 1.9, 7, sides=6, end_radius=5.0)
    slug.tube((2, 0, 0), 11, 5.2, 13, sides=8, end_radius=2.2)
    burst = Mesh()
    bursts = ((0, 1, 10, 44), (1, 0, 10, 36), (2, 0, 6, 34))
    for axis, flip, radius, length in bursts:
        for sign in (-1, 1):
            center = [0, 0, 0]
            center[axis] = sign * length * .35
            burst.tube(center, length, radius if flip and sign == 1 else 2, 8, 'xyz'[axis],
                       sides=5, end_radius=1 if sign == 1 else radius)
    return slug, burst


def audio(folder):
    rate = 48000
    rng = random.Random(14)

    def tone(t, frequency, sweep=0):
        return math.sin(math.tau * (frequency * t + sweep * t * t / 2))

    def save(name, seconds, sample):
        frames = bytearray()
        slow_noise = 0
        for i in range(round(seconds * rate)):
            time = i / rate
            noise = rng.uniform(-1, 1)
            slow_noise = .79 * slow_noise + .21 * noise
            fade = min(1., time * 1200, (seconds - time) * 130)
            amplitude = max(-.95, min(.95, sample(time, noise, slow_noise) * fade))
            frames.extend(struct.pack('<h', int(amplitude * 32767)))
        with wave.open(str(folder / ('S_RA_' + name + '.wav')), 'wb') as sound:
            sound.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
            sound.writeframes(frames)

    def decay(t, speed):
        return math.exp(-t * speed)

    def sequence(t, notes, attack_spacing, speed):
        return sum(.22 * decay(t - i * attack_spacing, speed) *
                   (tone(t - i * attack_spacing, note) + .25 * tone(t - i * attack_spacing, note * 2.01))
                   for i, note in enumerate(notes) if t > i * attack_spacing)

    save('Discharge', .23, lambda t, n, s: .47 * s * decay(t, 38) +
         .44 * tone(t, 152, -450) * decay(t, 32) + .22 * tone(t, 920, -2200) * decay(t, 53))
    save('Ricochet', .34, lambda t, n, s: .35 * n * decay(t, 95) +
         .35 * tone(t, 1890, -3200) * decay(t, 24) + .17 * tone(t, 3380, -4100) * decay(t, 29))
    save('ArmorHit', .21, lambda t, n, s: .47 * s * decay(t, 31) +
         .26 * tone(t, 440, -950) * decay(t, 32) + .14 * tone(t, 1080) * decay(t, 39))
    save('RobotDown', .57, lambda t, n, s: .44 * s * decay(t, 9) +
         .37 * tone(t, 89, -83) * decay(t, 8) + .2 * tone(t, 730, -1020) * decay(t, 10))
    save('Melee', .37, lambda t, n, s: .56 * s * decay(t, 17) + .35 * tone(t, 112, -98) * decay(t, 13))
    save('Pickup', .38, lambda t, n, s: sequence(t, (660, 991, 1320), .052, 17))
    save('Gate', .98, lambda t, n, s: (.34 * s + .25 * tone(t, 68, 109) + .09 * tone(t, 113, 51)) *
         min(1, t * 9) * decay(t, 2.4) + .34 * tone(t, 215) * decay(t, 5) * (1 if t > .12 else 0))
    save('WaveClear', 1.28, lambda t, n, s: sequence(t, (293.66, 440, 587.33), .16, 5.8))
    save('Victory', 2.1, lambda t, n, s: sequence(t, (293.66, 369.99, 440, 587.33, 880), .18, 4.1))
    save('Defeat', 1.5, lambda t, n, s: sequence(t, (246.94, 185, 123.47), .18, 5))
    # Frequencies and modulation repeat exactly at the loop boundary.
    frames = bytearray()
    for i in range(rate * 8):
        t = i / rate
        hum = .04 * tone(t, 48) + .027 * tone(t, 71) + (.016 + .011 * tone(t, .5)) * tone(t, 96)
        frames.extend(struct.pack('<h', int(hum * 32767)))
    with wave.open(str(folder / 'S_RA_ChamberHum.wav'), 'wb') as sound:
        sound.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
        sound.writeframes(frames)


def generate(folder):
    folder.mkdir(parents=True, exist_ok=True)
    textures(folder)
    slug, sparks = effects()
    meshes = {'PulseCarbine': make_weapon(), 'PlayerSuit': make_suit(),
              'Patrol': make_robot('Patrol'), 'Scout': make_robot('Scout'),
              'Heavy': make_robot('Heavy'), 'Bolt': slug, 'ImpactSpark': sparks}
    for name, mesh in meshes.items():
        mesh.save(folder / ('SM_RA_' + name + '.gltf'))
    audio(folder)


if __name__ == '__main__':
    import sys
    generate(Path(sys.argv[1]))
