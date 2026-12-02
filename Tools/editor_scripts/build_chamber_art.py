"""Import the original art and audio, then build UE materials and impact FX."""
import sys
from pathlib import Path
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *
from chamber_sources import generate


def import_sources():
    folder = OUT / 'Sources'
    generate(folder)
    tasks = []
    for source in sorted(folder.iterdir()):
        destination = SOUND if source.suffix == '.wav' else ART
        path = f'{destination}/{source.stem}'
        if source.suffix == '.gltf':
            path += '/StaticMeshes/' + source.stem
        assert not ASSET_EDITOR.does_asset_exist(path), path
        task = unreal.AssetImportTask()
        task.filename = str(source)
        task.destination_path = destination
        task.automated = True
        task.replace_existing = False
        task.save = False
        tasks.append((task, path))
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task for task, _ in tasks])
    for task, path in tasks:
        objects = task.get_objects()
        asset = next((obj for obj in objects if obj.get_path_name().split('.')[0] == path), None)
        assert asset, (path, [obj.get_path_name() for obj in objects])
        if isinstance(asset, unreal.StaticMesh):
            disable_nanite(asset)
        if asset.get_name() == 'S_RA_ChamberHum':
            asset.set_editor_property('looping', True)
        if asset.get_name() == 'T_RA_OpticsMask':
            asset.set_editor_property('srgb', False)
        save(asset)

    tools = unreal.AssetToolsHelpers.get_asset_tools()
    name = 'SA_RA_Chamber'
    assert not ASSET_EDITOR.does_asset_exist(f'{SOUND}/{name}')
    attenuation = tools.create_asset(name, SOUND, unreal.SoundAttenuation, unreal.SoundAttenuationFactory())
    settings = attenuation.get_editor_property('attenuation')
    settings.set_editor_property('attenuation_shape_extents', unreal.Vector(450, 0, 0))
    settings.set_editor_property('falloff_distance', 2100)
    attenuation.set_editor_property('attenuation', settings)
    save(attenuation)


def disable_nanite(asset):
    settings = asset.get_editor_property('nanite_settings')
    if settings.enabled:
        settings.enabled = False
        asset.set_editor_property('nanite_settings', settings)


def material(name, color, roughness, metallic=0, emission=0, texture=None, mask=False):
    name = 'M_RA_' + name
    assert not ASSET_EDITOR.does_asset_exist(f'{ART}/{name}')
    asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, ART, unreal.Material,
                                                                    unreal.MaterialFactoryNew())
    mel = unreal.MaterialEditingLibrary

    def expr(cls, x, y, **props):
        node = mel.create_material_expression(asset, cls, x, y)
        for key, value in props.items():
            node.set_editor_property(key, value)
        return node

    def connect(node, channel, prop):
        assert mel.connect_material_property(node, channel, getattr(unreal.MaterialProperty, 'MP_' + prop))

    def multiply(left, channel, right, x, y):
        node = expr(unreal.MaterialExpressionMultiply, x, y)
        assert mel.connect_material_expressions(left, channel, node, 'A')
        assert mel.connect_material_expressions(right, '', node, 'B')
        return node

    color_node = expr(unreal.MaterialExpressionConstant3Vector, -730, 30,
                      constant=unreal.LinearColor(*color, 1.0))
    color_out = ''
    if texture:
        sample = expr(unreal.MaterialExpressionTextureSample, -740, -250,
                      texture=existing(ART + '/T_RA_' + texture), sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
        color_node = multiply(sample, 'RGB', color_node, -420, -120)
        color_out = ''
    connect(color_node, color_out, 'BASE_COLOR')
    for i, (property_name, value) in enumerate((('ROUGHNESS', roughness), ('METALLIC', metallic))):
        connect(expr(unreal.MaterialExpressionConstant, -350, 130 + i * 120, r=value), '', property_name)
    if emission:
        emissive = multiply(color_node, color_out, expr(unreal.MaterialExpressionConstant, -510, 350, r=emission),
                            -255, -360)
        if mask:
            mask_node = expr(unreal.MaterialExpressionTextureSample, -740, -520,
                             texture=existing(ART + '/T_RA_OpticsMask'),
                             sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            emissive = multiply(mask_node, 'R', emissive, -70, -330)
        connect(emissive, '', 'EMISSIVE_COLOR')
    mel.recompile_material(asset)
    save(asset)


def build(import_art=True, completed_materials=()):
    assert unreal.SystemLibrary.get_engine_version().startswith('5.8.')
    if import_art:
        import_sources()
    materials = (
        ('Alloy', (1, 1, 1), .42, .27, 4.5, 'Alloy', True),
        ('FloorA', (.72, .82, .9), .82, 0, 0, 'Concrete'),
        ('FloorB', (.61, .71, .8), .86, 0, 0, 'Concrete'),
        ('FloorC', (.81, .89, .93), .79, 0, 0, 'Concrete'),
        ('Wall', (.56, .64, .72), .85, 0, 0, 'Concrete'),
        ('WallDark', (.24, .33, .42), .81, 0, 0, 'Concrete'),
        ('Frame', (.042, .059, .077), .43, .32),
        ('Galvanized', (.13, .184, .21), .48, .54),
        ('Rubber', (.018, .023, .027), .86),
        ('Reflector', (.08, .27, .29), .36, .44, 0, 'Concrete'),
        ('Paint', (.42, .46, .45), .79),
        ('Hazard', (.62, .31, .06), .65),
        ('GatePanel', (.22, .102, .04), .52, .31, 0, 'Concrete'),
        ('Cyan', (.10, .63, .85), .38, .23, 3.2),
        ('Amber', (1, .32, .058), .35, .18, 3.8),
        ('WhiteLamp', (.55, .75, .91), .45, 0, 5),
        ('BoltBlue', (.11, .68, 1), .45, 0, 8),
        ('BoltHot', (1, .37, .095), .45, 0, 9),
        ('DarkSurround', (.017, .024, .031), .92),
        ('Oil', (.082, .098, .104), .49),
    )
    for spec in materials:
        if spec[0] in completed_materials:
            assert isinstance(existing(ART + '/M_RA_' + spec[0]), unreal.Material)
        else:
            material(*spec)

    spark = make('BP_RA_ImpactSpark', unreal.Actor)
    visual(spark, 'Burst', 'ImpactSpark', 'BoltHot')
    B.compile_blueprint(spark)
    core.cdo(spark).set_editor_property('initial_life_span', .14)
    event = B.get_graph(spark, 'EventGraph')
    write(event, f'''(event EventTick (DeltaSeconds)
      (bind remaining ({N(event, 'GetLifeSpan')}))
      (bind size (+ 0.30 (* remaining 7.0)))
      ({N(event, 'SetActorScale3D')} :NewScale3D ({N(event, 'MakeVector')} :X size :Y size :Z size)))''')
    finish([spark], 'art_blueprint')
    unreal.log('CHAMBER_ART_VERIFIED')


if __name__ == '__main__':
    build()
