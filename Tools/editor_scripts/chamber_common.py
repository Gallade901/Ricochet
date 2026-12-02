"""Editor helpers for the single-room chamber. No runtime Python."""
import datetime
import shutil
from progression_common import *
from progression_common import BASE as PROGRESSION
import progression_common as progression


BASE = '/Game/RicochetArena/Chamber'
ART = BASE + '/Art'
SOUND = BASE + '/Audio'
ROOT = Path(unreal.Paths.project_dir()).resolve()
OUT = ROOT / 'Saved/Automation/Chamber'
LEVEL = BASE + '/Lvl_BallisticsChamber'
progression.BASE = core.BASE = BASE
progression.OUT = core.OUT = OUT
OUT.mkdir(parents=True, exist_ok=True)
ASSET_EDITOR = unreal.EditorAssetLibrary
SUBOBJECTS = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
SUBOBJECT_INFO = unreal.SubobjectDataBlueprintFunctionLibrary


def existing(path):
    asset = unreal.load_asset(path)
    assert asset, path
    return asset


def save(asset):
    assert ASSET_EDITOR.save_loaded_asset(asset, False), asset.get_path_name()


def backup(paths, stage):
    folder = ROOT / 'Saved/AutomationBackups' / (
        'Chamber_' + stage + '_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    for path in paths:
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / path, target)
    (OUT / ('backup_' + stage + '.txt')).write_text(str(folder), encoding='utf-8')
    return folder


def component(bp, name, inherited=False):
    for handle in SUBOBJECTS.k2_gather_subobject_data_for_blueprint(bp):
        data = SUBOBJECT_INFO.get_data(handle)
        obj = SUBOBJECT_INFO.get_associated_object(data)
        if obj and obj.get_name().removesuffix('_GEN_VARIABLE') == name:
            if inherited:
                obj = SUBOBJECT_INFO.get_object_for_blueprint(data, bp)
            assert obj, name
            return obj
    raise RuntimeError(f'{bp.get_name()} has no {name}')


def visual(bp, name, mesh_name, material, location=(0, 0, 0), scale=(1, 1, 1)):
    obj = core.A.add_component(bp, unreal.StaticMeshComponent.static_class(), name)
    obj.set_static_mesh(art_mesh(mesh_name))
    obj.set_material(0, existing(ART + '/M_RA_' + material))
    obj.set_editor_property('relative_location', unreal.Vector(*location))
    obj.set_editor_property('relative_scale3d', unreal.Vector(*scale))
    obj.set_editor_property('mobility', unreal.ComponentMobility.MOVABLE)
    obj.set_editor_property('can_ever_affect_navigation', False)
    obj.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    return obj


def art_mesh(name):
    name = 'SM_RA_' + name
    return existing(f'{ART}/{name}/StaticMeshes/{name}')


def edit_variable(bp, name, default):
    core.cdo(bp).set_editor_property(name, default)


def splice(node, output_name, added, input_name='execute'):
    output = pin(node, output_name, True)
    previous = list(output.list_connected_pins())
    for target in previous:
        assert output.break_single_pin_link(target)
    wire(node, output_name, added, input_name)
    for target in previous:
        assert pin(added, 'then', True).try_create_connection(target)


def sound_call(graph, name, location=None, volume=1.0, pitch=1.0):
    # Asset paths are emitted as quoted Blueprint object literals in graph DSL.
    path = f'"{SOUND}/S_RA_{name}.S_RA_{name}"'
    if location:
        return (f'(Native|PlaySoundAtLocation :Sound {path} :Location {location}'
                f' :VolumeMultiplier {volume} :PitchMultiplier {pitch}'
                f' :AttenuationSettings "{SOUND}/SA_RA_Chamber.SA_RA_Chamber")')
    return f'(Native|PlaySound2D :Sound {path} :VolumeMultiplier {volume} :PitchMultiplier {pitch})'


for name in ('PlaySoundAtLocation', 'PlaySound2D', 'GetActorOfClass', 'OpenLevel'):
    NATIVE[name] = '/Script/Engine.GameplayStatics:' + name
