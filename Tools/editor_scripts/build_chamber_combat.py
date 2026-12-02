"""Extend the saved combat assets with mesh and hit feedback, then author enemy variants."""
import sys
from pathlib import Path
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *


VARIANTS = {
    'Patrol': (50.0, 170.0, 7.0, 1.15, 5),
    'Scout': (50.0, 320.0, 8.0, 0.9, 5),
    'Heavy': (125.0, 145.0, 16.0, 1.35, 8),
}


def set_mesh(bp, name, model, material, location):
    template = component(bp, name)
    template.set_static_mesh(art_mesh(model))
    template.set_material(0, existing(ART + '/M_RA_' + material))
    template.set_editor_property('relative_location', unreal.Vector(*location))
    template.set_editor_property('relative_scale3d', unreal.Vector(1, 1, 1))
    return template


def after_call(bp, graph_name, node_title, function):
    graph = B.get_graph(bp, graph_name)
    graph_editor = unreal.BlueprintGraphEditor.get_graph_editor(graph)
    matches = [n for n in graph_editor.list_all_nodes()
               if n.get_node_title().split('\n')[0].replace(' ', '') == node_title.replace(' ', '')]
    assert len(matches) == 1, (graph_name, node_title, [n.get_node_title() for n in graph_editor.list_all_nodes()])
    new_call = call_node(graph, bp, function)
    new_call.set_node_pos(unreal.IntPoint(1100, 400))
    splice(matches[0], 'then', new_call)


def feedback(bp, function, sound, volume, pitch=1, spark=False, flash_scale=1, charge=False):
    g = fn(bp, function)
    B.compile_blueprint(bp)
    statements = [sound_call(g, sound, 'here', volume, pitch)]
    if spark:
        statements.append(f'''({N(g, 'SpawnActorfromClass')}
          :Class "{BASE}/BP_RA_ImpactSpark.BP_RA_ImpactSpark_C"
          :SpawnTransform ({N(g, 'MakeTransform')} :Location here
            :Rotation ({N(g, 'GetActorRotation')})
            :Scale ({N(g, 'MakeVector')} :X {flash_scale} :Y {flash_scale} :Z {flash_scale}))
          :CollisionHandlingOverride "AlwaysSpawn")''')
    if charge:
        statements.append(f'''({N(g, 'SetMaterial', 'Rendering|Material')} :self {V(bp, 'ProjectileVisual')}
          :ElementIndex 0 :Material "{ART}/M_RA_BoltHot.M_RA_BoltHot")''')
    location = f'({N(g, "GetActorLocation")})'
    if function == 'PlayDischarge':
        location = f'(+ {location} (* ({N(g, "GetActorForwardVector")}) 82.0))'
    write(g, f"(fn {function} () (bind here {location}) {' '.join(statements)})")


def restyle_health(widget):
    tool = unreal.get_default_object(unreal.UMGToolSet.static_class())
    descriptions = tool.call_method('GetWidgets', args=(widget,)).widgets
    fields = {str(entry.widget_name): entry.widget for entry in descriptions}
    fields['RobotTitle'].set_visibility(unreal.SlateVisibility.COLLAPSED)
    fields['HealthPanel'].set_width_override(56.0)
    fields['HealthPanel'].set_height_override(7.0)
    fields['BarHeight'].set_height_override(7.0)
    fields['HealthProgress'].set_fill_color_and_opacity(unreal.LinearColor(.95, .53, .22, 1))


def build():
    player = load(GAME + '/BP_RA_PlayerCharacter')
    projectile = load(GAME + '/BP_RA_RicochetProjectile')
    robot = load(ROBOT + '/BP_RA_TestRobot')
    health = load(ROBOT + '/WBP_RA_RobotHealth')
    hunter = load(PROGRESSION + '/BP_RA_HunterRobot')
    chip = load(GAME + '/BP_RA_Microchip')
    shared = [player, projectile, robot, health, chip]
    for bp, graph_name in [(player, 'PlayDischarge'), (projectile, 'PlayRicochet'),
                           (robot, 'PlayRobotDown'), (chip, 'PlayPickup')]:
        assert not unreal.BlueprintEditorLibrary.find_graph(bp, graph_name), f'{bp.get_name()} was already modified'
    for name in VARIANTS:
        assert not ASSET_EDITOR.does_asset_exist(BASE + '/BP_RA_' + name)

    backup([Path('Content') / (bp.get_path_name().split('.')[0].removeprefix('/Game/') + '.uasset')
            for bp in shared], 'combat')
    set_mesh(player, 'BodyVisual', 'PlayerSuit', 'Alloy', (0, 0, 0))
    set_mesh(player, 'WeaponVisual', 'PulseCarbine', 'Alloy', (39, 0, 0))
    set_mesh(projectile, 'ProjectileVisual', 'Bolt', 'BoltBlue', (0, 0, 0))
    restyle_health(health)

    edits = (
        (player, 'TryFire', 'Set Damage', 'PlayDischarge', 'Discharge', .73, 1, True, .55, False),
        (player, 'ReceiveRobotDamage', 'Set Player Health', 'PlayMelee', 'Melee', .76, 1, False, 1, False),
        (projectile, 'RegisterWallHit', 'Set Ricochet Count', 'PlayRicochet', 'Ricochet', .48, 1, True, 1, True),
        (robot, 'ReceiveProjectileDamage', 'Set Current Health', 'PlayArmorHit', 'ArmorHit', .62, 1, True, .7, False),
        (robot, 'Die', 'Set Is Dead', 'PlayRobotDown', 'RobotDown', .78, 1, False, 1, False),
        (chip, 'TryCollect', 'Set Collected', 'PlayPickup', 'Pickup', .56, 1, False, 1, False),
    )
    for bp, graph, title, function, *effect in edits:
        feedback(bp, function, *effect)
        after_call(bp, graph, title, function)
        B.compile_blueprint(bp, warnings_as_errors=True)

    variants = []
    for kind, (hp, speed, damage, seconds, chips) in VARIANTS.items():
        bp = make('BP_RA_' + kind, hunter.generated_class())
        for name in ('Body', 'Head', 'LeftArm', 'RightArm', 'LeftLeg', 'RightLeg', 'Eye'):
            template = component(bp, name, inherited=True)
            assert f'/{bp.get_name()}.' in template.get_path_name(), template.get_path_name()
            template.set_editor_property('visible', False)
            template.set_editor_property('hidden_in_game', True)
        healthbar = component(bp, 'HealthBar', inherited=True)
        assert f'/{bp.get_name()}.' in healthbar.get_path_name(), healthbar.get_path_name()
        healthbar.set_editor_property('relative_location', unreal.Vector(0, 0, 109 if kind != 'Scout' else 117))
        visual(bp, 'Chassis', kind, 'Alloy')
        B.compile_blueprint(bp, warnings_as_errors=True)
        for prop, value in (('MaxHealth', hp), ('MoveSpeed', speed), ('AttackDamage', damage),
                            ('AttackInterval', seconds), ('ChipDropValue', chips)):
            edit_variable(bp, prop, value)
        variants.append(bp)
    finish(shared + variants, 'combat_blueprints')
    unreal.log('CHAMBER_COMBAT_VERIFIED')


if __name__ == '__main__':
    build()
