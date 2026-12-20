"""Expand the saved chamber and use a chamber-specific follow camera.

Run in the editor commandlet with
-ini:Engine:[/Script/NavigationSystem.NavigationSystemV1]:bAutoCreateNavigationData=False
to leave the resized bounds for the normal runtime navigation build.
"""
import math
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_chamber_map import Chamber
from chamber_common import *


SCALE = math.sqrt(1.35)


def expand(chamber, scale_factor=SCALE, current_factor=1.0):
    dock_shift = 1200 * current_factor * (scale_factor - 1)
    side_shift = 1350 * current_factor * (scale_factor - 1)
    wing_scale = (1376 * current_factor * scale_factor - 906) / (1376 * current_factor - 906)
    seen = set()
    for actor in chamber.actors.get_all_level_actors():
        label = actor.get_actor_label()
        folder = str(actor.get_folder_path())
        position = actor.get_actor_location()
        scale = actor.get_actor_scale3d()
        x, y = position.x, position.y
        sx, sy = 1.0, 1.0
        if label == 'Fixed chamber camera':
            actor.set_editor_property('auto_activate_for_player', unreal.AutoReceiveInput.DISABLED)
            seen.add('camera')
            continue
        if isinstance(actor, unreal.NavMeshBoundsVolume):
            x, sx, sy = x * scale_factor, scale_factor, scale_factor
            seen.add('navigation')
        elif label.startswith('Dock ') or folder.endswith('/Robot docks'):
            x += dock_shift
        elif label.startswith('Five wave director'):
            points = actor.get_editor_property('SpawnPoints')
            actor.set_editor_property('SpawnPoints', [unreal.Vector(p.x + dock_shift, p.y, p.z) for p in points])
            seen.add('director')
            continue
        elif label.startswith('Player entry point'):
            x *= scale_factor
        elif folder.endswith('/Floor'):
            if label.startswith(('Slab ', 'Foundation')):
                x, y, sx, sy = x * scale_factor, y * scale_factor, scale_factor, scale_factor
            elif label.startswith(('Trench ', 'Recessed trench')):
                x, y = x * scale_factor, y + math.copysign(side_shift, y)
                sx = scale_factor if not label.startswith(('Trench grate', 'Trench marker')) else 1.0
            elif label.startswith(('Firing ', 'Floor calibration', 'Calibration ')):
                x *= scale_factor
            elif label.startswith(('Service hatch', 'Hatch latch')):
                x, y = x * scale_factor, y * scale_factor
        elif folder.endswith('/Structure'):
            if label.startswith('Cutaway '):
                x, sy = x * scale_factor, scale_factor
            elif label.startswith(('Outer ', 'Wall armor skirt', 'Cast panel', 'Buttress',
                                   'Side light ', 'External cooling pipe', 'Pipe support')):
                x, y = x * scale_factor, y + math.copysign(side_shift, y)
                if label.startswith(('Outer ', 'Wall armor skirt', 'Cast panel')):
                    sx = scale_factor
                elif label.startswith('External cooling pipe'):
                    scale.z *= scale_factor
            else:
                x += dock_shift
                if abs(y) > 906:
                    y = math.copysign(906 + (abs(y) - 906) * wing_scale, y)
                    if label.startswith(('North bulkhead', 'Bulkhead armor skirt', 'Wall facing')):
                        sy = wing_scale
        elif isinstance(actor, unreal.PointLight):
            if label.startswith(('Dock sodium', 'Gate spill', 'Bulkhead utility')):
                x += dock_shift
            else:
                x, y = x * scale_factor, y * scale_factor
        else:
            continue
        actor.set_actor_location(unreal.Vector(x, y, position.z), False, True)
        actor.set_actor_scale3d(unreal.Vector(scale.x * sx, scale.y * sy, scale.z))
    assert seen == {'navigation', 'camera', 'director'}, seen


def dress(chamber):
    chamber.folder = 'Maintenance details'
    piece = chamber.piece
    for x, y, yaw in ((-1030, -1170, 25), (970, 1140, -42)):
        piece('Work lamp base', (x, y, 4), (72, 50, 8), 'Frame', yaw)
        piece('Work lamp upright', (x, y, 39), (10, 10, 72), 'Galvanized', yaw)
        piece('Work lamp housing', (x, y, 78), (34, 54, 18), 'Frame', yaw)
        angle = math.radians(yaw)
        lens = (x + 17 * math.cos(angle), y + 17 * math.sin(angle), 77)
        piece('Work lamp lens', lens, (4, 39, 10), 'Amber', yaw)
        chamber.point('Work lamp pool', (x, y, 116), 100, 435, (251, 184, 116))
    for x, y, material in ((-1060, 1150, 'WallDark'), (-984, 1196, 'Galvanized'), (1010, -1165, 'WallDark')):
        piece('Steel drum', (x, y, 43), (60, 60, 86), material, mesh=chamber.cylinder)
        for z in (5, 28, 62, 82):
            piece('Drum hoop', (x, y, z), (64, 64, 4), 'Frame', mesh=chamber.cylinder)
        piece('Drum lid plug', (x + 14, y - 10, 87), (9, 9, 3), 'Galvanized', mesh=chamber.cylinder)
    for x, y, yaw in ((-465, -416, 19), (605, 411, -16)):
        piece('Ammunition case', (x, y, 10), (55, 37, 20), 'Frame', yaw)
        piece('Ammunition case lid', (x, y, 21), (58, 39, 4), 'Galvanized', yaw)
        for dx, dy, angle in ((36, 24, 21), (51, 15, -26), (32, 44, 75), (61, 43, 10)):
            piece('Spent brass casing', (x + dx, y + dy, 2.4), (4.8, 4.8, 14), 'Hazard',
                  angle, mesh=chamber.cylinder, pitch=90)
    for x, y in ((-976, -773), (716, 974), (325, 22)):
        piece('Maintenance access panel', (x, y, .7), (109, 66, 1.4), 'WallDark')
        for dx in (-43, 43):
            piece('Access panel grip', (x + dx, y, 1.9), (7, 27, 1.8), 'Galvanized')


def build():
    mode = load(BASE + '/BP_RA_ChamberGameMode')
    player = load(GAME + '/BP_RA_PlayerCharacter')
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    assert not ASSET_EDITOR.does_asset_exist(BASE + '/BP_RA_ChamberPlayer')
    backup([Path('Content/RicochetArena/Chamber/Lvl_BallisticsChamber.umap'),
            Path('Content/RicochetArena/Chamber/BP_RA_ChamberGameMode.uasset')], 'expansion')
    chamber_player = make('BP_RA_ChamberPlayer', player.generated_class())
    boom = component(chamber_player, 'CameraBoom', inherited=True)
    camera = component(chamber_player, 'ArenaCamera', inherited=True)
    for template in (boom, camera):
        assert '/BP_RA_ChamberPlayer.' in template.get_path_name(), template.get_path_name()
    boom.set_editor_property('target_arm_length', 1875.0)
    boom.set_editor_property('relative_rotation', unreal.Rotator(pitch=-69))
    boom.set_editor_property('absolute_rotation', True)
    boom.set_editor_property('do_collision_test', False)
    boom.set_editor_property('enable_camera_lag', True)
    boom.set_editor_property('camera_lag_speed', 12.0)
    boom.set_editor_property('camera_lag_max_distance', 105.0)
    camera.set_editor_property('field_of_view', 58.0)
    edit_variable(mode, 'default_pawn_class', chamber_player.generated_class())
    assert levels.load_level(LEVEL)
    chamber = Chamber()
    expand(chamber)
    dress(chamber)
    for actor in chamber.actors.get_all_level_actors():
        if isinstance(actor, unreal.RecastNavMesh):
            assert chamber.actors.destroy_actor(actor)
    assert levels.save_current_level()
    assert not any(isinstance(actor, unreal.RecastNavMesh) for actor in chamber.actors.get_all_level_actors())
    finish([chamber_player, mode], 'chamber_expansion')
    unreal.log(f'CHAMBER_EXPANSION_VERIFIED area={SCALE**2:.2f} camera_arm={boom.target_arm_length}')


if __name__ == '__main__':
    build()
