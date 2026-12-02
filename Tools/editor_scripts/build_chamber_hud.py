"""Author the chamber's Blueprint HUD and map-specific game mode."""
import sys
from pathlib import Path
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *


def build():
    mode_parent = load(GAME + '/BP_RA_GameMode')
    player = load(GAME + '/BP_RA_PlayerCharacter')
    director = load(BASE + '/BP_RA_WaveDirector')
    assert not ASSET_EDITOR.does_asset_exist(BASE + '/BP_RA_ChamberGameMode')
    hud = make('BP_RA_ChamberHUD', unreal.HUD)
    mode = make('BP_RA_ChamberGameMode', mode_parent.generated_class())
    objvar(hud, 'Director', director.generated_class())
    B.compile_blueprint(hud)
    B.compile_blueprint(mode)
    edit_variable(mode, 'hud_class', hud.generated_class())

    e = B.get_graph(hud, 'EventGraph')
    string_append = N(e, 'Append', 'Utilities|String')
    draw_text = N(e, 'DrawText', 'HUD')
    draw_rect = N(e, 'DrawRect', 'HUD')
    blue = '(.26,.86,1.0,1.0)'
    pale = '(.81,.88,.90,1.0)'
    muted = '(.58,.68,.74,1.0)'
    amber = '(1.0,.62,.26,1.0)'
    red = '(1.0,.32,.28,1.0)'
    background = '(.018,.034,.048,.88)'
    cyan_bar = '(.13,.74,.85,.96)'

    def color(value):
        return '"(' + ','.join(key + '=' + num for key, num in zip('RGBA', value[1:-1].split(','))) + ')"'

    def t(s):
        return '"' + s + '"'

    def join(*parts):
        text = parts[0]
        for part in parts[1:]:
            text = f'({string_append} {text} {part})'
        return text

    def txt(content, x, y, size=1, tint=pale):
        return (f'({draw_text} :Text {content} :ScreenX {x} :ScreenY {y}'
                f' :Scale {size} :TextColor {color(tint)})')

    def rect(x, y, width, height, tint=background):
        return (f'({draw_rect} :ScreenX {x} :ScreenY {y} :ScreenW {width}'
                f' :ScreenH {height} :RectColor {color(tint)})')

    def p(name):
        return G(player, name, 'player')

    def d(name):
        return G(director, name, 'director')

    ceil = N(e, 'Ceil', 'Math|Float')
    phase_countdown = join(t('ФАЗА  /  '), f'({ceil} cooldown)', t(' c'))
    phase_label = (f"(select {p('StealthActive')} {t('ФАЗА АКТИВНА')}"
                   f" (select (<= cooldown 0.0) {t('E  /  Фаза готова')} {phase_countdown}))")
    write(e, f'''(event EventReceiveDrawHUD (SizeX SizeY)
      (if (not {K('IsObjectValid', Object=V(hud, 'Director'))})
        (bind actor (Native|GetActorOfClass :ActorClass "{BASE}/BP_RA_WaveDirector.BP_RA_WaveDirector_C"))
        (bind cast ({core.node(e, 'CastToBP_RA_WaveDirector')} :Object actor)
          (:then {S(hud, 'Director', 'cast')}) (:CastFailed)))
      (bind director {V(hud, 'Director')})
      (bind player ({core.node(e, 'CastToBP_RA_PlayerCharacter')} :Object ({N(e, 'GetPlayerCharacter')}))
        (:then
          {rect(24, 24, 216, 92)}
          {rect(24, 24, 3, 92, cyan_bar)}
          {txt(t('СОСТОЯНИЕ'), 39, 32, 1, muted)}
          {txt(join(t('HP  '), f"({N(e, 'Ceil', 'Math|Float')} {p('PlayerHealth')})"), 39, 52, 1.55)}
          {txt(join(t('ЧИПЫ  '), p('Microchips')), 134, 58, 1.13, amber)}
          {rect(39, 94, 186, 6, '(.10,.18,.22,1)')}
          (bind width (* ({N(e, 'Clamp(Float)', 'Math|Float')} :Value (/ {p('PlayerHealth')} {p('MaxPlayerHealth')}) :Min 0.0 :Max 1.0) 186.0))
          {rect(39, 94, 'width', 6, cyan_bar)}
          (bind now ({N(e, 'GetGameTimeinSeconds')}))
          (bind footX (- (/ SizeX 2.0) 252.0))
          (bind footY (- SizeY 51.0))
          {rect('footX', 'footY', 504, 31)}
          {txt(t('WASD  Движение   /   ЛКМ  Огонь   /   Tab  Мастерская'), '(+ footX 20.0)', '(+ footY 7.0)', 1.03)}
          (if {p('StealthOwned')}
            (bind cooldown (- {p('NextStealthReady')} now))
            {rect(24, 124, 216, 33)}
            {txt(phase_label, 39, 132, 1.09, blue)})
          (if {K('IsObjectValid', Object='director')}
            (bind right (- SizeX 251.0))
            (bind state {d('WaveState')})
            (bind index {d('WaveIndex')})
            {rect('right', 24, 227, 92)}
            {rect('(+ right 224.0)', 24, 3, 92, cyan_bar)}
            {txt(join(t('ВОЛНА  '), '(select (<= index 0) 1 index)', t(' / 5')), '(+ right 14.0)', 34, 1.48)}
            (if (== state 1)
              {txt(join(t('ОСТАЛОСЬ  '), d('Remaining')), '(+ right 15.0)', 76, 1.1, amber)}
              (elif (== state 0)
                (bind sec ({N(e, 'Ceil', 'Math|Float')} (- {d('NextAction')} now)))
                {txt(join('(select (== index 0) "ВОРОТА ЧЕРЕЗ  " "ДО СЛЕДУЮЩЕЙ  ")', '(select (> sec 0) sec 0)', t(' c')),
                      '(+ right 15.0)', 76, 1.05, blue)}))
            (if (or (>= state 2) {p('PlayerDead')})
              (bind modalX (- (/ SizeX 2.0) 209.0))
              (bind modalY (- (/ SizeY 2.0) 61.0))
              (bind won (and (== state 2) (not {p('PlayerDead')})))
              {rect('modalX', 'modalY', 418, 122, '(.015,.035,.048,.96)')}
              {rect('modalX', 'modalY', 418, 3, cyan_bar)}
              (if won
                {txt(t('ИСПЫТАНИЕ ПРОЙДЕНО'), '(+ modalX 30.0)', '(+ modalY 20.0)', 1.95, blue)}
                (else {txt(t('ИСПЫТАНИЕ ПРЕРВАНО'), '(+ modalX 30.0)', '(+ modalY 20.0)', 1.95, red)}))
              {txt(t('R  /  Новый забег'), '(+ modalX 30.0)', '(+ modalY 76.0)', 1.25)}))
        )
        (:CastFailed)))''')
    finish([hud, mode], 'hud_blueprints')
    unreal.log('CHAMBER_HUD_VERIFIED')


if __name__ == '__main__':
    build()
