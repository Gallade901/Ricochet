"""Build the single playable room and its two connected spawn recesses."""
import math
import random
import sys
from pathlib import Path
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *


GATE_Y = (-690, 690)
START = (-680, 0, 100)
CAMERA_POSITION = (-2210, 0, 4700)
CAMERA_PITCH = -65.0
FILL_INTENSITY = .70
LIGHTS = (
    ('Overhead fluorescent L', (-395, -875, 575), 1350, 1750, (173, 212, 247), False),
    ('Overhead fluorescent R', (-395, 875, 575), 1350, 1750, (173, 212, 247), False),
    ('Side bounce fill L', (528, -875, 283), 465, 960, (157, 199, 236), False),
    ('Side bounce fill R', (528, 875, 283), 465, 960, (157, 199, 236), False),
    ('Bulkhead utility lamp', (957, 0, 361), 900, 950, (215, 234, 255), True),
    ('Dock sodium lamp L', (1325, -690, 239), 250, 560, (255, 166, 94), False),
    ('Dock sodium lamp R', (1325, 690, 239), 250, 560, (255, 166, 94), False),
    ('Gate spill L', (1096, -690, 194), 340, 570, (255, 177, 107), False),
    ('Gate spill R', (1096, 690, 194), 340, 570, (255, 177, 107), False),
    ('South fill', (-1000, 0, 360), 610, 1150, (153, 191, 226), False),
)


class Chamber:
    def __init__(self):
        self.actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
        self.wall_class = existing(GAME + '/BP_RA_RicochetWall').generated_class()
        self.cube = existing('/Engine/BasicShapes/Cube')
        self.cylinder = existing('/Engine/BasicShapes/Cylinder')
        self.materials = {}
        self.folder = 'Structure'

    def actor(self, cls, label, position, yaw=0, pitch=0, roll=0):
        a = self.actors.spawn_actor_from_class(cls, unreal.Vector(*position),
                                                unreal.Rotator(pitch=pitch, yaw=yaw, roll=roll))
        assert a, label
        a.set_actor_label(label)
        a.set_folder_path('Chamber/' + self.folder)
        return a

    def piece(self, label, position, size, material, yaw=0, block=False, reflector=False,
              mesh=None, pitch=0, roll=0):
        a = self.actor(self.wall_class if reflector else unreal.StaticMeshActor, label, position, yaw, pitch, roll)
        c = a.static_mesh_component
        c.set_static_mesh(mesh or self.cube)
        a.set_actor_scale3d(unreal.Vector(*(v / 100 for v in size)))
        if material not in self.materials:
            self.materials[material] = existing(f'{ART}/M_RA_{material}')
        c.set_material(0, self.materials[material])
        c.set_editor_property('can_ever_affect_navigation', block or reflector)
        if block or reflector:
            c.set_collision_profile_name('BlockAll')
        else:
            c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
            c.set_editor_property('cast_shadow', not material in ('Amber', 'Cyan', 'WhiteLamp', 'Paint'))
        return a

    def text(self, label, value, position, height, rgb, yaw=180, pitch=0):
        actor = self.actor(unreal.TextRenderActor, label, position, yaw=yaw, pitch=pitch)
        c = actor.text_render
        c.set_text(value)
        c.set_world_size(height)
        c.set_text_render_color(unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
        c.set_horizontal_alignment(unreal.HorizTextAligment.EHTA_CENTER)
        c.set_vertical_alignment(unreal.VerticalTextAligment.EVRTA_TEXT_CENTER)
        return actor

    def point(self, label, loc, lumens, radius, rgb, shadow=False):
        a = self.actor(unreal.PointLight, label, loc)
        c = a.light_component
        c.set_editor_property('mobility', unreal.ComponentMobility.MOVABLE)
        c.set_editor_property('intensity_units', unreal.LightUnits.LUMENS)
        c.set_editor_property('intensity', lumens)
        c.set_editor_property('attenuation_radius', radius)
        c.set_editor_property('source_radius', 36)
        c.set_editor_property('light_color', unreal.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
        c.set_editor_property('cast_shadows', shadow)

    def floor(self):
        self.folder = 'Floor'
        rng = random.Random(147)
        self.piece('Foundation', (150, 0, -26), (3200, 2780, 50), 'Frame', block=True)
        self.piece('Dark surround', (0, 0, -98), (8600, 8400, 50), 'DarkSurround')
        for i in range(8):
            for j in range(9):
                x, y = -1050 + 300 * i, -1200 + 300 * j
                self.piece(f'Slab {i + 1:02d}-{j + 1:02d}', (x, y, -2.2), (297, 297, 4.4),
                           rng.choices(['FloorA', 'FloorB', 'FloorC'], [65, 20, 15])[0],
                           yaw=rng.choice((0, 90, 180, 270)))
        for y in GATE_Y:
            self.piece('Dock floor', (1384, y, -2), (366, 434, 4), 'FloorB')
        for side in (-1, 1):
            y = side * 1193
            self.piece('Recessed trench', (0, y, .4), (2220, 54, 2), 'Frame')
            self.piece('Trench edge', (0, y + 29, 1.0), (2220, 3, 2), 'Galvanized')
            self.piece('Trench edge', (0, y - 29, 1.0), (2220, 3, 2), 'Galvanized')
            for i in range(28):
                self.piece('Trench grate', (-1080 + 80 * i, y, 2), (7, 49, 2), 'Galvanized')
            for x in (-960, -480, 0, 480, 960):
                self.piece('Trench marker', (x, y - side * 39, 1.2), (54, 4.5, 2.4), 'Cyan')
        # A compact start stencil and corner alignment marks guide the eye without filling the lanes.
        for x in (-845, -500):
            for y in (-206, 206):
                self.piece('Calibration marking', (x, y, .8), (57, 6, 1.6), 'Paint')
                self.piece('Calibration marking', (x, y - math.copysign(28, y), .8), (6, 57, 1.6), 'Paint')
        self.text('Floor calibration', 'FIRING LINE  /  07', (-866, 0, 2.5), 28, (145, 172, 174), yaw=180, pitch=90)
        for x, y in ((-895, 730), (-710, -848), (-25, 790), (935, -242), (560, 990), (920, 433)):
            self.piece('Service hatch', (x, y, .6), (97, 60, 1.2), 'WallDark', yaw=rng.randrange(0, 360, 90))
            self.piece('Hatch latch', (x - 9, y, 1.3), (11, 34, 1.4), 'Frame')

    def shell(self):
        self.folder = 'Structure'
        self.piece('Cutaway south wall', (-1220, 0, 56), (48, 2770, 116), 'WallDark', reflector=True)
        self.piece('Cutaway wall cap', (-1220, 0, 117), (54, 2770, 10), 'Frame')
        for side in (-1, 1):
            y = side * 1350
            self.piece('Outer bank surface', (0, y, 86), (2470, 54, 176), 'Wall', reflector=True)
            self.piece('Outer wall cap', (0, y, 177), (2475, 60, 12), 'Frame')
            self.piece('Wall armor skirt', (0, y - side * 25.8, 24), (2440, 4, 48), 'Frame')
            for i in range(7):
                x = -1035 + 345 * i
                self.piece('Cast panel', (x, y + side * 24, 94), (329, 15, 157), 'WallDark')
                self.piece('Buttress', (x - 163, y + side * 37, 91), (30, 45, 185), 'Galvanized')
            for x in (-880, -290, 330, 950):
                self.piece('Side light housing', (x, y - side * 18, 148), (126, 28, 29), 'Frame')
                self.piece('Side light lens', (x, y - side * 30, 144), (107, 11, 6), 'WhiteLamp')
        for low, high in ((-1376, -906), (-474, 474), (906, 1376)):
            center = (low + high) / 2
            self.piece('North bulkhead', (1196, center, 158), (64, high - low, 320), 'Wall', reflector=True)
            self.piece('North bulkhead cap', (1196, center, 322), (75, high - low, 12), 'Frame')
            self.piece('Bulkhead armor skirt', (1163, center, 33), (5, high - low - 10, 64), 'Frame')
            n = round((high - low) / 160)
            for i in range(n):
                y = low + (high - low) * (i + .5) / n
                self.piece('Wall facing', (1165, y, 175), (4, (high - low) / n - 8, 215), 'WallDark' if i % 3 == 2 else 'Wall')
        self.piece('Control panel backing', (1156, 0, 210), (16, 445, 148), 'Frame')
        self.piece('Control panel inset', (1147, 0, 210), (4, 425, 126), 'WallDark')
        self.piece('Control panel light', (1144, 0, 279), (5, 418, 3), 'Cyan')
        self.text('Chamber title', 'RICOCHET', (1141, 0, 227), 69, (192, 220, 226))
        self.text('Chamber designation', 'BALLISTICS LAB    /    CHAMBER 07', (1141, 0, 169), 23, (127, 177, 186))
        for y in (-350, 350):
            self.piece('Bulkhead light casing', (1149, y, 263), (31, 112, 24), 'Frame')
            self.piece('Bulkhead light diffuser', (1132, y, 261), (6, 89, 8), 'WhiteLamp')
        for y in (-1055, 1055):
            self.piece('Panel conduit', (1145, y, 143), (31, 10, 157), 'Galvanized')
            self.piece('Junction terminal', (1123, y, 114), (35, 91, 62), 'Frame')
            self.piece('Terminal light', (1103, y - 13, 118), (6, 32, 9), 'Cyan')
        for y in (-1480, 1480):
            for z in (136, 173):
                self.piece('External cooling pipe', (0, y, z), (31, 31, 2400), 'Galvanized',
                           mesh=self.cylinder, pitch=90)
            for x in (-975, -489, 0, 489, 975):
                self.piece('Pipe support', (x, y, 138), (37, 105, 121), 'Frame')

    def bank(self, label, x, y, yaw, length):
        self.folder = 'Reflectors'
        angle = math.radians(yaw)

        def part(name, local, size, material, bump=0):
            a, b, z = local
            lx = x + a * math.cos(angle) - b * math.sin(angle)
            ly = y + a * math.sin(angle) + b * math.cos(angle)
            return self.piece(label + ' ' + name, (lx, ly, z), size, material, yaw + bump)

        a = self.piece(label + ' ricochet face', (x, y, 68), (48, length, 138), 'Reflector',
                       yaw, reflector=True)
        part('base', (0, 0, 5), (72, length + 28, 10), 'Frame')
        part('top rail', (0, 0, 140), (52, length + 6, 9), 'Galvanized')
        for sign in (-1, 1):
            part('impact stripe', (sign * 24.7, 0, 116), (2, length - 26, 4), 'Cyan')
            for end in (-1, 1):
                part('reinforced edge', (sign * 24.5, end * (length / 2 - 15), 67), (3, 24, 131), 'Frame')
                part('warning strip', (0, end * (length / 2 + 23), .95), (69, 8, 1.9), 'Hazard')
        return a

    def docks(self):
        self.folder = 'Robot docks'
        gate_class = existing(BASE + '/BP_RA_ServiceGate').generated_class()
        gates = []
        for index, y in enumerate(GATE_Y, 1):
            tag = f'Dock {index:02d}'
            gates.append(self.actor(gate_class, tag + ' shutter', (1186, y, 0)))
            for sign in (-1, 1):
                rail_y = y + sign * 226
                self.piece(tag + ' guide wall', (1387, rail_y, 142), (389, 32, 287), 'WallDark', reflector=True)
                self.piece(tag + ' vertical frame', (1165, rail_y, 145), (70, 31, 294), 'Frame')
                self.piece(tag + ' rail lamp', (1128, rail_y, 126), (6, 8, 113), 'Amber')
                self.piece(tag + ' dock track', (1359, y + sign * 126, 1.2), (512, 10, 2), 'Galvanized')
                self.piece(tag + ' track lamp', (1308, y + sign * 127, 2.4), (168, 4, 2), 'Amber')
            self.piece(tag + ' end stop', (1580, y, 142), (34, 467, 288), 'Frame', reflector=True)
            self.piece(tag + ' end stop plating', (1559, y, 143), (10, 420, 211), 'WallDark')
            self.piece(tag + ' RESTRICTED hatch', (1552, y, 140), (7, 172, 190), 'Galvanized')
            self.piece(tag + ' status lamp', (1545, y, 202), (8, 72, 10), 'Amber')
            self.piece(tag + ' lintel', (1175, y, 281), (103, 467, 78), 'Frame')
            self.piece(tag + ' motor cover', (1186, y, 400), (87, 459, 179), 'WallDark')
            self.piece(tag + ' serial plate', (1139, y, 334), (11, 254, 53), 'Galvanized')
            self.text(tag + ' number', f'SERVICE  /  {index:02d}', (1132, y, 337), 31, (224, 214, 181))
            for h in range(12):
                self.piece(tag + ' threshold hazard', (1129, y - 184 + 33.5 * h, 1.1),
                           (29, 11, 2.2), 'Hazard', yaw=-35)
        return gates

    def lights(self):
        self.folder = 'Lighting and camera'
        a = self.actor(unreal.DirectionalLight, 'Cool high bay fill', (-400, 250, 950), yaw=-35, pitch=-61)
        c = a.light_component
        c.set_editor_property('mobility', unreal.ComponentMobility.MOVABLE)
        c.set_editor_property('intensity', FILL_INTENSITY)
        c.set_editor_property('light_color', unreal.Color(r=191, g=212, b=239, a=255))
        c.set_editor_property('light_source_angle', 3)
        for light in LIGHTS:
            self.point(*light)

        camera = self.actor(unreal.CameraActor, 'Fixed chamber camera', CAMERA_POSITION, pitch=CAMERA_PITCH)
        camera.set_editor_property('auto_activate_for_player', unreal.AutoReceiveInput.PLAYER0)
        camera.camera_component.set_editor_property('field_of_view', 52.0)
        camera.camera_component.set_editor_property('constrain_aspect_ratio', False)
        return camera


def build():
    assert not ASSET_EDITOR.does_asset_exist(LEVEL)
    mode = existing(BASE + '/BP_RA_ChamberGameMode')
    director_class = existing(BASE + '/BP_RA_WaveDirector').generated_class()
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    assert levels.new_level(LEVEL)
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    assert world.get_path_name() == LEVEL + '.Lvl_BallisticsChamber'
    world.get_world_settings().set_editor_property('default_game_mode', mode.generated_class())
    chamber = Chamber()
    chamber.floor()
    chamber.shell()
    chamber.bank('Bank A', 212, -570, 26, 438)
    chamber.bank('Bank B', -344, 553, -27, 424)
    gates = chamber.docks()
    camera = chamber.lights()
    chamber.folder = 'Gameplay'
    chamber.actor(unreal.PlayerStart, 'Player entry point', START)
    director = chamber.actor(director_class, 'Five wave director', (0, 0, 250))
    director.set_editor_property('GateA', gates[0])
    director.set_editor_property('GateB', gates[1])
    points = [unreal.Vector(1430, y + offset, 85) for offset in (-90, 90) for y in GATE_Y]
    director.set_editor_property('SpawnPoints', points)
    ambience = chamber.actor(unreal.AmbientSound, 'Chamber ventilation', (0, 0, 0))
    ambience.audio_component.set_sound(existing(SOUND + '/S_RA_ChamberHum'))
    ambience.audio_component.set_editor_property('volume_multiplier', .42)
    bounds = chamber.actor(unreal.NavMeshBoundsVolume, 'Combat and service lane navigation', (129, 0, 100))
    bounds.set_actor_scale3d(unreal.Vector(15, 14, 3))
    assert bounds.get_actor_bounds(False)[1].x > 1450, 'Navigation volume has no usable brush bounds'
    setup_navigation(world, bounds)
    assert levels.save_current_level()
    (OUT / 'map_build.json').write_text(json.dumps({
        'map': LEVEL, 'actors': len(chamber.actors.get_all_level_actors()),
        'gate_actors': [a.get_actor_label() for a in gates],
        'spawn_points': [[p.x, p.y, p.z] for p in points],
        'camera': camera.get_actor_label(),
    }, indent=2), encoding='utf-8')
    unreal.log('CHAMBER_MAP_VERIFIED')


if __name__ == '__main__':
    build()
