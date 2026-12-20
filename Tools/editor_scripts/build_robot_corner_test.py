"""Author opt-in Blueprint checks for pursuit around the chamber's walls and props."""
import math
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *


def build(revise_own_tests=False):
    hunter = load(PROGRESSION + '/BP_RA_HunterRobot')
    patrol = load(BASE + '/BP_RA_Patrol')
    player = load(GAME + '/BP_RA_PlayerCharacter')
    director = load(BASE + '/BP_RA_WaveDirector')
    chamber = load(BASE + '/BP_RA_ChamberGameMode')
    if revise_own_tests:
        test = load(BASE + '/BP_RA_RobotCornerTest')
        mode = load(BASE + '/BP_RA_RobotCornerTestMode')
        backup([Path('Content/RicochetArena/Chamber/BP_RA_RobotCornerTest.uasset')], 'prop_tests')
    else:
        test = make('BP_RA_RobotCornerTest', unreal.Actor)
        mode = make('BP_RA_RobotCornerTestMode', chamber.generated_class())
        objvar(test, 'TestPlayer', player.generated_class())
        B.add_object_variable(test, 'Robots', hunter.generated_class(), container_type=ContainerType.ARRAY)
        var(test, 'Stage', 'int', 0)
        var(test, 'Passed', 'bool', True)
        var(test, 'Escaped', 'int', 0)
    if 'WentAroundProp' not in B.list_variables(test):
        B.add_variable(test, 'WentAroundProp', 'bool')

    def graph(name, inputs=()):
        return B.get_graph(test, name) if revise_own_tests else fn(test, name, inputs)

    step = graph('Step')
    start = graph('StartTest')
    check = graph('Check', [('Result', 'bool'), ('Label', 'string')])
    single = graph('StartSingle')
    group = graph('StartGroup')
    verify = graph('CountEscaped', [('Origin', 'Vector'), ('WallNormal', 'Vector')])
    def existing_or_new(name, inputs=()):
        return unreal.BlueprintEditorLibrary.find_graph(test, name) or fn(test, name, inputs)

    barrel = existing_or_new('StartBarrel')
    ammo = existing_or_new('StartAmmoCase')
    prop = existing_or_new('CheckPropRoute', [('Origin', 'Vector'), ('Deadline', 'float'), ('Now', 'float')])
    on_crate = existing_or_new('StartPlayerOnCase')
    lamp = existing_or_new('StartLamp')
    B.compile_blueprint(test)

    def text_log(g, text):
        return f'({N(g, "PrintString")} :InString {text} :bPrintToScreen false :bPrintToLog true)'

    def check_result(result, label):
        return F(test, 'Check', Result=result, Label=f'"{label}"')

    def vector(g, x, y, z):
        return f'({N(g, "MakeVector")} :X {x:.4f} :Y {y:.4f} :Z {z:.4f})'

    def offset(g, cx, cy, yaw, x, y, z):
        angle = math.radians(yaw)
        return vector(g, cx + x * math.cos(angle) - y * math.sin(angle),
                      cy + x * math.sin(angle) + y * math.cos(angle), z)

    def spawn(g, bp, location, yaw):
        return f'''({N(g, 'SpawnActorfromClass')} :Class "{bp.generated_class().get_path_name()}"
          :SpawnTransform ({N(g, 'MakeTransform')} :Location {location}
            :Rotation ({N(g, 'MakeRotator')} :Yaw {yaw})) :CollisionHandlingOverride "AlwaysSpawn")'''

    append = N(check, 'Append', 'Utilities|String')
    write(check, f'''(fn Check (Result Label)
      {text_log(check, f'({append} (select Result "CORNER_PASS " "CORNER_FAIL ") Label)')}
      (if (not Result) {S(test, 'Passed', 'false')}))''')
    write(start, f'''(fn StartTest ()
      (bind found (Native|GetActorOfClass :ActorClass "{director.generated_class().get_path_name()}"))
      (bind d ({core.node(start,'CastToBP_RA_WaveDirector')} :Object found)
        (:then
          {S(director,'NextAction','1000.0','d')}
          (bind p ({core.node(start,'CastToBP_RA_PlayerCharacter')} :Object ({N(start,'GetPlayerCharacter')}))
            (:then {S(test,'TestPlayer','p')} {F(test,'StartSingle')})
            (:CastFailed {check_result('false','player_loaded')}))
        )
        (:CastFailed {check_result('false','director_loaded')})))''')

    for g, label, bank, target, robots, stage in (
        (single, 'StartSingle', (212, -570, 26), (-72, 0), [(68, 0)], '1'),
        (group, 'StartGroup', (-344, 553, -27), (-86, 45),
         [(89, 84), (91, 6), (90, -74), (180, 20)], '2'),
        (barrel, 'StartBarrel', (45, -1125, 0), (-190, 0), [(185, 0)], '3'),
        (ammo, 'StartAmmoCase', (-465, -416, 0), (-190, 0), [(185, 0)], '4'),
        (on_crate, 'StartPlayerOnCase', (-465, -416, 0), (0, 0), [(-420, 0)], '5'),
        (lamp, 'StartLamp', (-1030, -1170, 0), (-190, 0), [(185, 0)], '6'),
    ):
        cx, cy, yaw = bank
        statements = []
        for i, (x, y) in enumerate(robots):
            name = f'enemy{i}'
            statements.extend([
                f'(bind {name} {spawn(g, patrol, offset(g, cx, cy, yaw, x, y, 85), yaw + 180)})',
                f'({N(g,"Add","Utilities|Array")} :TargetArray {V(test,"Robots")} :NewItem {name})',
            ])
        write(g, f'''(fn {label} ()
          (for enemy {V(test,'Robots')} ({N(g,'DestroyActor')} :self enemy))
          ({N(g,'Clear','Utilities|Array')} :TargetArray {V(test,'Robots')})
          {S(test,'WentAroundProp','false')}
          (bind p {V(test,'TestPlayer')})
          {S(player,'PlayerHealth','10000.0','p')}
          ({N(g,'SetActorLocation')} :self p :NewLocation {offset(g,cx,cy,yaw,*target,145 if stage == '5' else 90)}
            :bSweep false :bTeleport true)
          {' '.join(statements)}
          {S(test,'Stage',stage)})''')

    write(verify, f'''(fn CountEscaped (Origin WallNormal)
      {S(test,'Escaped','0')}
      (for enemy {V(test,'Robots')}
        (bind here ({N(verify,'GetActorLocation')} :self enemy))
        (bind side ({N(verify,'DotProduct','Math|Vector')} :A (- here Origin) :B WallNormal))
        {text_log(verify, f'({N(verify,"Append","Utilities|String")} "CORNER_POSITION " here)')}
        (if (< side -52.0) {S(test,'Escaped',f"(+ {V(test,'Escaped')} 1)")})))''')
    get_robot = N(prop, 'Get(acopy)', 'Utilities|Array')
    write(prop, f'''(fn CheckPropRoute (Origin Deadline Now)
      (bind enemy ({get_robot} {V(test,'Robots')} 0))
      (bind here ({N(prop,'GetActorLocation')} :self enemy))
      (bind offset (- here Origin))
      (if (or (> (.y offset) 42.0) (< (.y offset) -42.0)) {S(test,'WentAroundProp','true')})
      (if (> Now Deadline)
        (bind cleared (and {V(test,'WentAroundProp')} (< (.x offset) -55.0)))
        (if (== {V(test,'Stage')} 3)
          {check_result('cleared','robot_goes_around_barrel')}
          {F(test,'StartAmmoCase')}
          (elif (== {V(test,'Stage')} 4)
            {check_result('cleared','robot_goes_around_ammo_case')}
            {F(test,'StartPlayerOnCase')}
            (else
              {check_result('cleared','robot_goes_around_work_lamp')}
              {text_log(prop, f'(select {V(test,"Passed")} "CORNER_RUNTIME_VERIFIED" "CORNER_RUNTIME_FAILED")')}
              ({N(prop,'QuitGame')} :QuitPreference "Quit" :bIgnorePlatformRestrictions true))))))''')
    write(step, f'''(fn Step ()
      (bind now ({N(step,'GetGameTimeInSeconds')}))
      (bind stage {V(test,'Stage')})
      (if (> now 47.0)
        {text_log(step, '"CORNER_RUNTIME_TIMEOUT"')}
        ({N(step,'QuitGame')} :QuitPreference "Quit" :bIgnorePlatformRestrictions true)
        (elif (== stage 0)
          (if (> now 1.4) {S(test,'Stage','-1')} {F(test,'StartTest')})
          (elif (and (== stage 1) (> now 8.0))
            {F(test,'CountEscaped', Origin=vector(step,212,-570,0), WallNormal=vector(step,.898794,.438371,0))}
            {check_result(f"(== {V(test,'Escaped')} 1)",'robot_goes_around_wall_inside_attack_range')}
            {check_result(f"(< {G(player,'PlayerHealth',V(test,'TestPlayer'))} 10000.0)",'robot_attacks_when_wall_is_cleared')}
            {F(test,'StartGroup')}
            (elif (and (== stage 2) (> now 20.0))
              {F(test,'CountEscaped', Origin=vector(step,-344,553,0), WallNormal=vector(step,.891007,-.453990,0))}
              {check_result(f"(== {V(test,'Escaped')} 4)",'four_robots_clear_the_same_reflector')}
              {F(test,'StartBarrel')}
              (elif (== stage 3)
                {F(test,'CheckPropRoute',Origin=vector(step,45,-1125,0),Deadline='25.0',Now='now')}
                (elif (== stage 4)
                  {F(test,'CheckPropRoute',Origin=vector(step,-465,-416,0),Deadline='30.0',Now='now')}
                  (elif (and (== stage 5) (> now 36.0))
                    (bind pos ({N(step,'GetActorLocation')} :self {V(test,'TestPlayer')}))
                    {check_result('(> (.z pos) 100.0)','player_is_standing_on_ammo_case')}
                    {check_result(f"(< {G(player,'PlayerHealth',V(test,'TestPlayer'))} 10000.0)",'robot_reaches_player_standing_on_ammo_case')}
                    {F(test,'StartLamp')}
                    (elif (== stage 6)
                      {F(test,'CheckPropRoute',Origin=vector(step,-1030,-1170,0),Deadline='42.0',Now='now')})))))))))''')
    if not revise_own_tests:
        event = B.get_graph(test,'EventGraph')
        write(event, f"(event EventTick (DeltaSeconds) {F(test,'Step')})")
        boot = B.get_graph(mode,'EventGraph')
        write(boot, f"(event EventBeginPlay {spawn(boot,test,vector(boot,0,0,1000),0)})")
        edit_variable(mode, 'hud_class', unreal.HUD.static_class())
    finish([test] if revise_own_tests else [test, mode], 'robot_corner_test_build')
    unreal.log('AI_CORNER_TEST_BUILD_VERIFIED')


if __name__ == '__main__':
    build()
