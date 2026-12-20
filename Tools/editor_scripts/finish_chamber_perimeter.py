"""Extend the current chamber and make large decorative props navigation obstacles."""
import math
import random
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from expand_chamber import Chamber, SCALE, expand
from chamber_common import *
from chamber_sources import Mesh
from build_chamber_art import disable_nanite


def tree_mesh():
    name = 'SM_RA_IndoorTree'
    package = f'{ART}/{name}/StaticMeshes/{name}'
    found = unreal.load_asset(package)
    if found:
        return found
    mesh = Mesh()
    rng = random.Random(58)
    mesh.tube((0, 0, 32), 66, 4.1, 4, 'z', sides=7, end_radius=2.1)
    for i in range(10):
        radius = rng.uniform(19, 29)
        angle = i * 2.4
        x, y = math.cos(angle) * radius * .55, math.sin(angle) * radius * .55
        height = rng.uniform(64, 106)
        rings = []
        for z, width in ((height - 13, .52), (height - 3, 1), (height + 9, .8), (height + 17, .35)):
            ring = []
            for j in range(7):
                turn = angle + j * math.tau / 7
                r = radius * width * rng.uniform(.86, 1.12)
                ring.append((x + math.cos(turn) * r, y + math.sin(turn) * r, z))
            rings.append(ring)
        mesh.shell(rings, 11, 5 if i % 4 == 0 else 11)
    folder = OUT / 'Sources' / 'Perimeter'
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f'{name}.gltf'
    mesh.save(file)
    task = unreal.AssetImportTask()
    task.filename = str(file)
    task.destination_path = ART
    task.automated = True
    task.replace_existing = False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = next(a for a in task.get_objects() if isinstance(a, unreal.StaticMesh))
    disable_nanite(asset)
    save(asset)
    return asset


def set_blocking(actor):
    component = actor.static_mesh_component
    component.set_collision_profile_name('BlockAll')
    component.set_editor_property('can_ever_affect_navigation', True)


def set_ammo_footprint(volume, p):
    # Cover the low case and the scattered casings as one navigation obstacle.
    volume.set_actor_location(unreal.Vector(p.x + 20, p.y + 18, 37), False, True)
    volume.set_actor_rotation(unreal.Rotator(), True)
    volume.set_actor_scale3d(unreal.Vector(1.08, .90, .88))
    volume.set_area_class(unreal.NavAreaNull.static_class())


def mark_case(chamber, case):
    set_blocking(case)
    p = case.get_actor_location()
    chamber.folder = 'Prop navigation'
    volume = chamber.actor(unreal.NavModifierVolume, 'Ammo case walkaround', (p.x, p.y, 37))
    set_ammo_footprint(volume, p)


def build():
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    assert levels.load_level(LEVEL)
    chamber = Chamber()
    actors = chamber.actors.get_all_level_actors()
    assert not any(a.get_actor_label() == 'Bank C ricochet face' for a in actors), 'Perimeter already expanded'
    backup([Path('Content/RicochetArena/Chamber/Lvl_BallisticsChamber.umap')], 'perimeter')
    expand(chamber, scale_factor=math.sqrt(1.15), current_factor=SCALE)
    for actor in actors:
        if actor.get_actor_label() == 'Steel drum':
            set_blocking(actor)
        elif actor.get_actor_label() == 'Ammunition case':
            mark_case(chamber, actor)

    chamber.bank('Bank C', 490, 1447, 77, 212)
    chamber.folder = 'Perimeter details'
    tree = tree_mesh()
    for i, (x, y) in enumerate(((-1070, -1582), (-330, -1582), (830, -1582),
                               (-1120, 1582), (-400, 1582), (1080, 1582)), 1):
        label = f'Planter {i:02d}'
        chamber.piece(label, (x, y, 22), (65, 65, 44), 'Frame', mesh=chamber.cylinder, block=True)
        chamber.piece(label + ' rim', (x, y, 42), (73, 73, 7), 'Galvanized', mesh=chamber.cylinder)
        chamber.piece(label + ' soil', (x, y, 46), (61, 61, 3), 'Oil', mesh=chamber.cylinder)
        foliage = chamber.piece(label + ' tree', (x, y, 46), (93, 93, 96 + i * 3), 'Alloy',
                                yaw=i * 53, mesh=tree)
        assert foliage.static_mesh_component.get_editor_property('static_mesh') == tree
    for i, (x, y) in enumerate(((45, -1125), (1010, 1045)), 1):
        label = f'Perimeter drum {i:02d}'
        chamber.piece(label, (x, y, 43), (60, 60, 86), 'WallDark', mesh=chamber.cylinder, block=True)
        for z in (5, 28, 62, 82):
            chamber.piece(label + ' hoop', (x, y, z), (64, 64, 4), 'Frame', mesh=chamber.cylinder)
        chamber.piece(label + ' lid plug', (x + 14, y - 10, 87), (9, 9, 3), 'Galvanized', mesh=chamber.cylinder)
    for actor in chamber.actors.get_all_level_actors():
        if isinstance(actor, unreal.RecastNavMesh):
            assert chamber.actors.destroy_actor(actor)
    assert levels.save_current_level()
    assert not any(isinstance(a, unreal.RecastNavMesh) for a in chamber.actors.get_all_level_actors())
    unreal.log('CHAMBER_PERIMETER_VERIFIED area_growth=15% trees=6 extra_drums=2 third_reflector_cm=212')


if __name__ == '__main__':
    build()
