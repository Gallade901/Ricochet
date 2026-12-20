"""Author opt-in Blueprint checks on the chamber's actual angled reflectors."""
import math
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *


def build():
    hunter = load(PROGRESSION + '/BP_RA_HunterRobot')
    patrol = load(BASE + '/BP_RA_Patrol')
    player = load(GAME + '/BP_RA_PlayerCharacter')
    director = load(BASE + '/BP_RA_WaveDirector')
    chamber = load(BASE + '/BP_RA_ChamberGameMode')
    test = make('BP_RA_RobotCornerTest', unreal.Actor)
    mode = make('BP_RA_RobotCornerTestMode', chamber.generated_class())
    objvar(test, 'TestPlayer', player.generated_class())
    B.add_object_variable(test, 'Robots', hunter.generated_class(), container_type=ContainerType.ARRAY)
    var(test, 'Stage', 'int', 0)
    var(test, 'Passed', 'bool', True)
    var(test, 'Escaped', 'int', 0)
    step = fn(test, 'Step')
    start = fn(test, 'StartTest')
    check = fn(test, 'Check', [('Result', 'bool'), ('Label', 'string')])
    single = fn(test, 'StartSingle')
    group = fn(test, 'StartGroup')
    verify = fn(test, 'CountEscaped', [('Origin', 'Vector'), ('WallNormal', 'Vector')])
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
          (bind p {V(test,'TestPlayer')})
          {S(player,'PlayerHealth','10000.0','p')}
          ({N(g,'SetActorLocation')} :self p :NewLocation {offset(g,cx,cy,yaw,*target,90)}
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
    write(step, f'''(fn Step ()
      (bind now ({N(step,'GetGameTimeInSeconds')}))
      (bind stage {V(test,'Stage')})
      (if (> now 23.0)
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
              {text_log(step, f'(select {V(test,"Passed")} "CORNER_RUNTIME_VERIFIED" "CORNER_RUNTIME_FAILED")')}
              ({N(step,'QuitGame')} :QuitPreference "Quit" :bIgnorePlatformRestrictions true))))))''')
    event = B.get_graph(test,'EventGraph')
    write(event, f"(event EventTick (DeltaSeconds) {F(test,'Step')})")
    boot = B.get_graph(mode,'EventGraph')
    write(boot, f"(event EventBeginPlay {spawn(boot,test,vector(boot,0,0,1000),0)})")
    edit_variable(mode, 'hud_class', unreal.HUD.static_class())
    finish([test, mode], 'robot_corner_test_build')
    unreal.log('AI_CORNER_TEST_BUILD_VERIFIED')


if __name__ == '__main__':
    build()
