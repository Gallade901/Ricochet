"""Patch startup focus, victory travel and the shared upgrade economy."""
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *


NATIVE.update({
    'InputGameOnly': '/Script/UMG.WidgetBlueprintLibrary:SetInputMode_GameOnly',
    'CaptureViewportMouse': '/Script/Engine.GameplayStatics:SetViewportMouseCaptureMode',
    'FocusGame': '/Script/UMG.WidgetBlueprintLibrary:SetFocusToGameViewport',
})


def build():
    player = load(GAME + '/BP_RA_PlayerCharacter')
    shop = load(PROGRESSION + '/WBP_RA_UpgradeShop')
    director = load(BASE + '/BP_RA_WaveDirector')
    assert not unreal.BlueprintEditorLibrary.find_graph(director, 'RestartAfterVictory')
    assert not unreal.BlueprintEditorLibrary.find_graph(player, 'FocusStartupInput')
    backup([Path('Content') / (a.get_path_name().split('.')[0].removeprefix('/Game/') + '.uasset')
            for a in (player, shop, director)], 'input_restart_prices')

    cost = B.get_graph(player, 'GetUpgradeCost')
    write(cost, f'''(fn GetUpgradeCost (Choice)
      (if (== Choice 0) (return (+ 30 (* {V(player,'DamageUpgradeLevel')} 5)))
        (elif (== Choice 1) (return (+ 30 (* {V(player,'FireUpgradeLevel')} 5)))
          (elif (== Choice 2) (return 40) (else (return 2147483647))))))''')

    focus = fn(player, 'FocusStartupInput')
    B.compile_blueprint(player)
    write(focus, f'''(fn FocusStartupInput ()
      (bind pc ({N(focus,'GetPlayerController','Game')}))
      (if {K('IsObjectValid', Object='pc')}
        (Native|InputGameOnly :PlayerController pc)
        (Native|CaptureViewportMouse :MouseCaptureMode "CapturePermanently_IncludingInitialMouseDown")
        (Native|FocusGame)))''')
    events = B.get_graph(player, 'EventGraph')
    editor = unreal.BlueprintGraphEditor.get_graph_editor(events)
    begin = editor.find_event_node('ReceiveBeginPlay')
    assert begin
    delay = editor.add_call_function_node('/Script/Engine.KismetSystemLibrary:DelayUntilNextTick')
    assert delay
    delay.set_node_pos(unreal.IntPoint(50, -430))
    # Keep the existing initialization synchronous, then acquire focus after possession.
    initial = next(n for n in editor.list_all_nodes() if 'InitializeProgression' in n.get_node_title().replace(' ', ''))
    splice(initial, 'then', delay)
    native_focus = call_node(events, player, 'FocusStartupInput')
    native_focus.set_node_pos(unreal.IntPoint(350, -430))
    splice(delay, 'then', native_focus)

    refresh = B.get_graph(shop, 'RefreshShop')
    append = N(refresh, 'Append', 'Utilities|String')
    set_text = N(refresh, 'SetText(Text)', 'Widget')
    enabled = N(refresh, 'SetIsEnabled', 'Widget')

    def price(choice):
        return F(player, 'GetUpgradeCost', self='p', Choice=str(choice))

    def label(name, value):
        return f'({set_text} :self {V(shop,name)} :InText {value})'

    def button(name, condition):
        return f'({enabled} :self {V(shop,name)} :bInIsEnabled {condition})'

    def get(name):
        return G(player, name, 'p')

    damage_label = f'({append} ({append} "Урон: " {get("WeaponDamage")}) ({append} " | Цена: " damage))'
    rate_label = f'({append} ({append} "Интервал: " {get("FireInterval")}) ({append} " с | Цена: " rate))'
    stealth_label = f'(select {get("StealthOwned")} "Прозрачность куплена. Активация: E" ({append} "Прозрачность на 5 с | Цена: " stealth))'
    write(refresh, f'''(fn RefreshShop ()
      (bind p ({core.node(refresh,'CastToBP_RA_PlayerCharacter')} :Object ({N(refresh,'GetPlayerCharacter')}))
        (:then
          (bind damage {price(0)})
          (bind rate {price(1)})
          (bind stealth {price(2)})
          {label('BalanceLabel',f'({append} "ПОИНТЫ: " {get("Microchips")})')}
          {label('DamageLabel',damage_label)}
          {label('RateLabel',rate_label)}
          {label('StealthLabel',stealth_label)}
          {button('DamageButton',f'(and (>= {get("Microchips")} damage) (< {get("DamageUpgradeLevel")} {get("MaxUpgradeLevel")}))')}
          {button('RateButton',f'(and (>= {get("Microchips")} rate) (< {get("FireUpgradeLevel")} {get("MaxUpgradeLevel")}))')}
          {button('StealthButton',f'(and (>= {get("Microchips")} stealth) (not {get("StealthOwned")}))')})
        (:CastFailed)))''')
    tool = unreal.get_default_object(unreal.UMGToolSet.static_class())
    fields = {str(entry.widget_name): entry.widget for entry in tool.call_method('GetWidgets', args=(shop,)).widgets}
    fields['StealthButtonText'].set_text('КУПИТЬ ПРОЗРАЧНОСТЬ')

    restart = fn(director, 'RestartAfterVictory')
    B.compile_blueprint(director)
    write(restart, f'''(fn RestartAfterVictory ()
      (if (== {V(director,'WaveState')} 2)
        (Native|OpenLevel :LevelName "{LEVEL}")))''')
    update = B.get_graph(director, 'UpdateRun')
    editor = unreal.BlueprintGraphEditor.get_graph_editor(update)
    old_key = next(n for n in editor.list_all_nodes() if 'WasInputKeyJustPressed' in n.get_node_title().replace(' ', ''))
    old_travel = next(n for n in editor.list_all_nodes() if 'OpenLevel' in n.get_node_title().replace(' ', ''))
    key = editor.add_call_function_node('/Script/Engine.PlayerController:IsInputKeyDown')
    assert key
    key.set_node_pos(old_key.get_node_pos())
    key_target = pin(old_key, 'self').list_connected_pins()[0]
    assert key_target.try_create_connection(pin(key, 'self'))
    assert pin(key, 'Key').set_pin_value('(KeyName=R)')
    old_result = pin(old_key, 'ReturnValue', True)
    condition = old_result.list_connected_pins()[0]
    assert old_result.break_single_pin_link(condition)
    assert pin(key, 'ReturnValue', True).try_create_connection(condition)
    new_travel = call_node(update, director, 'RestartAfterVictory')
    new_travel.set_node_pos(old_travel.get_node_pos())
    old_exec = pin(old_travel, 'execute')
    pressed_branch = old_exec.list_connected_pins()[0]
    assert pressed_branch.break_single_pin_link(old_exec)
    assert pressed_branch.try_create_connection(pin(new_travel, 'execute'))
    editor.remove_nodes([old_key, old_travel])
    finish([player, shop, director], 'input_restart_prices')
    unreal.log('CHAMBER_INPUT_RESTART_PRICES_VERIFIED')


if __name__ == '__main__':
    build()
