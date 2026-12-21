"""Use the player Blueprint's existing defeat restart input after victory."""
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *


def graph_editor(graph):
    return unreal.BlueprintGraphEditor.get_graph_editor(graph)


def named_node(editor, text):
    matches = [
        node for node in editor.list_all_nodes()
        if text in ''.join(node.get_node_title().split())
    ]
    assert len(matches) == 1, (text, [node.get_node_title() for node in matches])
    return matches[0]


def build():
    player = load(GAME + '/BP_RA_PlayerCharacter')
    director = load(BASE + '/BP_RA_WaveDirector')
    members = unreal.BlueprintEditorLibrary.list_member_variable_names(player, False)
    assert 'RunWon' not in [str(name) for name in members]
    backup([
        Path('Content/RicochetArena/CoreMechanics/BP_RA_PlayerCharacter.uasset'),
        Path('Content/RicochetArena/Chamber/BP_RA_WaveDirector.uasset'),
    ], 'victory_restart_input')

    B.add_variable(player, 'RunWon', 'bool')
    B.compile_blueprint(player)
    assert not core.cdo(player).get_editor_property('RunWon')

    update_player = graph_editor(B.get_graph(player, 'UpdatePlayerGameplay'))
    dead = named_node(update_player, 'GetPlayerDead')
    dead_pin = pin(dead, 'PlayerDead', True)
    condition_input, = dead_pin.list_connected_pins()
    assert dead_pin.break_single_pin_link(condition_input)
    won = update_player.add_get_member_variable_node('RunWon', player.generated_class().get_path_name())
    finished = update_player.add_call_function_node('/Script/Engine.KismetMathLibrary:BooleanOR')
    assert won and finished
    position = dead.get_node_pos()
    won.set_node_pos(unreal.IntPoint(position.x, position.y + 110))
    finished.set_node_pos(unreal.IntPoint(position.x + 185, position.y + 55))
    wire(dead, 'PlayerDead', finished, 'A')
    wire(won, 'RunWon', finished, 'B')
    assert pin(finished, 'ReturnValue', True).try_create_connection(condition_input)

    finish_wave = graph_editor(B.get_graph(director, 'FinishWave'))
    victory, = [
        node for node in finish_wave.list_all_nodes()
        if 'SetWaveState' in ''.join(node.get_node_title().split())
        and pin(node, 'WaveState').get_pin_value() == '2'
    ]
    run_player = finish_wave.add_get_member_variable_node('RunPlayer', director.generated_class().get_path_name())
    set_won = finish_wave.add_set_member_variable_node('RunWon', player.generated_class().get_path_name())
    assert run_player and set_won
    position = victory.get_node_pos()
    run_player.set_node_pos(unreal.IntPoint(position.x + 110, position.y - 150))
    set_won.set_node_pos(unreal.IntPoint(position.x + 255, position.y - 15))
    wire(run_player, 'RunPlayer', set_won, 'self')
    assert pin(set_won, 'RunWon').set_pin_value('true')
    splice(victory, 'then', set_won)

    update_run = graph_editor(B.get_graph(director, 'UpdateRun'))
    key = named_node(update_run, 'IsInputKeyDown')
    key_branch_pin, = pin(key, 'ReturnValue', True).list_connected_pins()
    key_branch = key_branch_pin.get_owning_node()
    restart = named_node(update_run, 'RestartAfterVictory')
    level = named_node(update_run, 'GetCurrentLevelName')
    restart_trigger, = pin(restart, 'execute').list_connected_pins()
    level_trigger, = pin(level, 'execute').list_connected_pins()
    assert restart_trigger.get_owning_node() == level
    assert level_trigger.get_owning_node() == key_branch
    controller_pin, = pin(key, 'self').list_connected_pins()
    obsolete_nodes = [restart, level, key_branch, key]
    if len(controller_pin.list_connected_pins()) == 1:
        obsolete_nodes.append(controller_pin.get_owning_node())
    update_run.remove_nodes(obsolete_nodes)
    unreal.BlueprintEditorLibrary.remove_function_graph(director, 'RestartAfterVictory')
    assert not unreal.BlueprintEditorLibrary.find_graph(director, 'RestartAfterVictory')
    finish([player, director], 'victory_restart_input')
    unreal.log('CHAMBER_VICTORY_RESTART_INPUT_VERIFIED')


if __name__ == '__main__':
    build()
