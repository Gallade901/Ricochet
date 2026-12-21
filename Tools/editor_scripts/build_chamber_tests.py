"""Author opt-in runtime checks that execute in the real chamber map."""
import sys
from pathlib import Path
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *

NATIVE['GetCommandLine'] = '/Script/Engine.KismetSystemLibrary:GetCommandLine'
NATIVE['ExecuteConsoleCommand'] = '/Script/Engine.KismetSystemLibrary:ExecuteConsoleCommand'
NATIVE['MouseCaptureAsInt'] = '/Script/Engine.KismetMathLibrary:Conv_ByteToInt'


def build(revise_own_tests=False):
    chamber_mode = load(BASE + '/BP_RA_ChamberGameMode')
    player = load(GAME + '/BP_RA_PlayerCharacter')
    bullet = load(GAME + '/BP_RA_RicochetProjectile')
    wall = load(GAME + '/BP_RA_RicochetWall')
    robot = load(ROBOT + '/BP_RA_TestRobot')
    hunter = load(PROGRESSION + '/BP_RA_HunterRobot')
    director = load(BASE + '/BP_RA_WaveDirector')
    gate = load(BASE + '/BP_RA_ServiceGate')
    if revise_own_tests:
        test = load(BASE + '/BP_RA_ChamberRuntimeTest')
        test_mode = load(BASE + '/BP_RA_ChamberTestMode')
        defeat_mode = load(BASE + '/BP_RA_ChamberDefeatTestMode')
        backup([Path(f'Content/RicochetArena/Chamber/{test.get_name()}.uasset')], 'test_revision')
    else:
        test = make('BP_RA_ChamberRuntimeTest', unreal.Actor)
        test_mode = make('BP_RA_ChamberTestMode', chamber_mode.generated_class())
        defeat_mode = make('BP_RA_ChamberDefeatTestMode', test_mode.generated_class())
        for name, kind, value in (('Stage', 'int', 0), ('Passed', 'bool', True), ('DefeatScenario', 'bool', False),
                                  ('LastClear', 'int', 0), ('FoundScout', 'bool', False), ('FoundHeavy', 'bool', False)):
            var(test, name, kind, value)
        var(test_mode, 'DefeatScenario', 'bool', False)
        unreal.BlueprintEditorLibrary.set_blueprint_variable_expose_on_spawn(test, 'DefeatScenario', True)
        for name, bp in (('Director', director), ('Player', player), ('PerimeterBolt', bullet), ('AngledBolt', bullet),
                         ('FirstPatrol', hunter), ('SecondPatrol', hunter), ('DamageSource', bullet)):
            objvar(test, name, bp.generated_class())

    def graph(name, inputs=()):
        return B.get_graph(test, name) if revise_own_tests else fn(test, name, inputs)

    for name in ('CameraBeforeMove', 'PlayerBeforeMove'):
        if name not in B.list_variables(test):
            B.add_variable(test, name, 'Vector')
    B.compile_blueprint(test)
    check = graph('Check', [('Condition', 'bool'), ('Label', 'string')])
    initialize = graph('InitializeChecks')
    bounce = graph('CheckBounce')
    arrival = graph('CheckArrival', [('NextStage', 'int')])
    combat = graph('BeginCombatCheck')
    waves = graph('CheckWaves')
    step = graph('Step')
    finish_test = graph('FinishTest')
    if not revise_own_tests:
        for bp in (test, test_mode, defeat_mode):
            B.compile_blueprint(bp)
        edit_variable(defeat_mode, 'DefeatScenario', True)

    def v(name):
        return V(test, name)

    def s(name, value):
        return S(test, name, value)

    def f(name, **args):
        return F(test, name, **args)

    def d(name):
        return G(director, name, v('Director'))

    def p(name):
        return G(player, name, v('Player'))

    def expect(condition, label):
        return f('Check', Condition=condition, Label=f'"{label}"')

    def alive_list(g):
        return f'({N(g, "GetAllActorsOfClass")} :ActorClass "{hunter.generated_class().get_path_name()}")'

    def loc(g, actor):
        return f'({N(g, "GetActorLocation")} :self {actor})'

    def camera_location(g):
        manager = f'({N(g, "GetPlayerCameraManager", "Game")})'
        return f'({N(g, "GetCameraLocation")} :self {manager})'

    def relocate(g, pos):
        return f'({N(g, "SetActorLocation")} :self {v("Player")} :NewLocation {pos} :bTeleport true)'

    def get(g, array, index):
        return f'({N(g, "Get(acopy)", "Utilities|Array")} {array} {index})'

    def instantiate(g, bp, x, y, z, yaw):
        return f'''({N(g,'SpawnActorfromClass')} :Class "{bp.generated_class().get_path_name()}"
          :SpawnTransform ({N(g,'MakeTransform')} :Location ({N(g,'MakeVector')} :X {x} :Y {y} :Z {z})
            :Rotation ({N(g,'MakeRotator')} :Yaw {yaw})) :CollisionHandlingOverride "AlwaysSpawn")'''

    def log(g, value):
        return f'({N(g, "PrintString")} :InString {value} :bPrintToScreen false :bPrintToLog true)'

    def trace(g, label, value):
        return log(g, f'({N(g,"Append","Utilities|String")} "CHAMBER_TRACE {label} " {value})')

    write(check, f'''(fn Check (Condition Label)
      (bind status (select Condition "CHAMBER_PASS " "CHAMBER_FAIL "))
      {log(check, f'({N(check,"Append","Utilities|String")} status Label)')}
      (if (not Condition) {s('Passed','false')}))''')
    write(finish_test, f'''(fn FinishTest ()
      {log(finish_test, f'(select {v("Passed")} "CHAMBER_RUNTIME_VERIFIED" "CHAMBER_RUNTIME_FAILED")')}
      ({N(finish_test, 'QuitGame')} :QuitPreference "Quit" :bIgnorePlatformRestrictions true))''')
    g = initialize
    pc = N(g, 'GetPlayerController', 'Game')
    view = N(g, 'GetViewTarget', 'Pawn')
    write(g, f'''(fn InitializeChecks ()
      (bind found (Native|GetActorOfClass :ActorClass "{director.generated_class().get_path_name()}"))
      (bind d ({core.node(g,'CastToBP_RA_WaveDirector')} :Object found)
        (:then
          {s('Director', 'd')}
          (bind p ({core.node(g,'CastToBP_RA_PlayerCharacter')} :Object ({N(g,'GetPlayerCharacter')}))
            (:then
              {s('Player', 'p')}
              (bind camera ({view} :self ({pc})))
              {expect('(== camera p)','player_is_view_target')}
              {expect(f"(== {K('MouseCaptureAsInt',InByte='('+N(g,'GetViewportMouseCaptureMode')+')')} 2)",
                      'mouse_capture_set_at_startup')}
              {s('CameraBeforeMove', camera_location(g))}
              {s('PlayerBeforeMove', loc(g,'p'))}
              (bind height (- (.z {v('CameraBeforeMove')}) (.z {v('PlayerBeforeMove')})))
              {expect('(and (> height 1550.0) (< height 2000.0))','camera_is_closer')}
              {relocate(g,f"(+ {v('PlayerBeforeMove')} ({N(g,'MakeVector')} :Y 240.0))")}
              {expect(f"(and (== {d('WaveIndex')} 0) (== {d('WaveSpawned')} 0))", 'warmup_precedes_spawn')}
              {expect(f"(and (not {G(gate, 'GateOpen', d('GateA'))}) (not {G(gate, 'GateOpen', d('GateB'))}))", 'gates_initially_closed')}
              {s('PerimeterBolt', instantiate(g, bullet, -680, 1000, 96, 90))}
              {s('AngledBolt', instantiate(g, bullet, -85, -570, 96, 0))}
              {s('Stage', '1')})
            (:CastFailed {expect('false', 'player_present')} {f('FinishTest')})))
        (:CastFailed {expect('false', 'director_present')} {f('FinishTest')})))''')
    g = bounce
    write(g, f'''(fn CheckBounce ()
      (bind pos {camera_location(g)})
      {expect(f"(> (- (.y pos) (.y {v('CameraBeforeMove')})) 190.0)",'camera_follows_player_movement')}
      {relocate(g,v('PlayerBeforeMove'))}
      (bind edge {v('PerimeterBolt')})
      (bind bank {v('AngledBolt')})
      (if (and {K('IsObjectValid', Object='edge')} {K('IsObjectValid', Object='bank')})
        (bind edgeForward ({N(g, 'GetActorForwardVector')} :self edge))
        (bind bankForward ({N(g, 'GetActorForwardVector')} :self bank))
        {trace(g, 'perimeter_heading', 'edgeForward')}
        {trace(g, 'bank_heading', 'bankForward')}
        {expect(f"(and {G(bullet,'HasRicocheted','edge')} (< (.y edgeForward) -0.8))", 'perimeter_real_bounce')}
        {expect(f"(and {G(bullet,'HasRicocheted','bank')} (and (< (.x bankForward) -0.35) (< (.y bankForward) -0.45)))",
                'angled_bank_changes_trajectory')}
        ({N(g, 'DestroyActor')} :self edge)
        ({N(g, 'DestroyActor')} :self bank)
        (else {expect('false', 'physics_bolts_alive')}))
      {s('Stage', '2')})''')
    g = arrival
    write(g, f'''(fn CheckArrival (NextStage)
      (bind robots {alive_list(g)})
      (bind count ({N(g, 'Length', 'Utilities|Array')} :TargetArray robots))
      (if (>= count (- NextStage 2))
        (bind newcomer {get(g, 'robots', '(- NextStage 3)')})
        (bind pos {loc(g, 'newcomer')})
        {trace(g, 'dock_spawn', 'pos')}
        (if (== NextStage 3)
          {s('FirstPatrol','newcomer')}
          {expect('(and (> (.x pos) 1220.0) (< (.y pos) 0.0))', 'first_robot_spawns_behind_left_gate')}
          {expect(f"(and {G(gate, 'GateOpen', d('GateA'))} (> {G(gate, 'LiftHeight', d('GateA'))} 340.0))", 'left_shutter_opens_before_spawn')}
          {expect(f"(and (== {G(robot,'MaxHealth','newcomer')} 50.0) (== {G(hunter,'MoveSpeed','newcomer')} 170.0))", 'patrol_stats_loaded')}
          (else
            {s('SecondPatrol','newcomer')}
            {expect('(and (> (.x pos) 1220.0) (> (.y pos) 0.0))', 'second_robot_spawns_behind_right_gate')}))
        {s('Stage','NextStage')}))''')
    g = combat
    write(g, f'''(fn BeginCombatCheck ()
      (bind first {v('FirstPatrol')})
      (bind second {v('SecondPatrol')})
      (bind a {loc(g, 'first')})
      (bind b {loc(g, 'second')})
      {trace(g, 'first_patrol', 'a')}
      {trace(g, 'second_patrol', 'b')}
      {trace(g, 'first_path_found', G(hunter, 'PathReady', 'first'))}
      {trace(g, 'second_path_found', G(hunter, 'PathReady', 'second'))}
      {expect('(and (< (.x a) 1140.0) (< (.x b) 1140.0))','both_dock_routes_reach_arena')}
      {expect(f"(and (== {d('WaveSpawned')} 4) (== {d('AliveCount')} 4))", 'first_wave_concurrency_cap')}
      {expect(f"(and (== {d('WaveBudget')} 8) (== {d('Remaining')} 8))", 'first_wave_total_is_eight')}
      (if {v('DefeatScenario')}
        {F(player, 'ReceiveRobotDamage', self=v('Player'), Amount='5000.0')}
        {s('Stage', '6')}
        (else
          {S(player, 'PlayerHealth', '10000.0', v('Player'))}
          (bind slug {instantiate(g, bullet, -500, 0, 4000, 0)})
          {s('DamageSource', 'slug')}
          ({N(g, 'SetLifeSpan')} :self slug :InLifespan 0.0)
          {S(bullet,'Damage','500.0', 'slug')}
          {F(robot, 'ReceiveProjectileDamage', self='first', IncomingDamage='500.0', Source='slug')}
          {expect(f"(== {G(robot, 'CurrentHealth', 'first')} 50.0)", 'direct_damage_still_rejected')}
          (bind bank (Native|GetActorOfClass :ActorClass "{wall.generated_class().get_path_name()}"))
          {F(bullet, 'RegisterWallHit', self='slug', HitActor='bank')}
          {expect(G(bullet, 'HasRicocheted', 'slug'), 'reflection_charges_damage')}
          ({N(g, 'SetGlobalTimeDilation')} :TimeDilation 3.0)
          {s('Stage', '5')})))''')
    g = waves
    write(g, f'''(fn CheckWaves ()
      (bind state {d('WaveState')})
      (bind index {d('WaveIndex')})
      (if (and (== state 0) (> index {v('LastClear')}))
        {s('LastClear','index')}
        {expect(f"(== {d('RosterIndex')} (* index (+ index 7)))", 'exact_wave_budget_spawned')}
        {expect(f"(and (not {G(gate, 'GateOpen', d('GateA'))}) (not {G(gate, 'GateOpen', d('GateB'))}))", 'gates_shut_in_intermission')}
        (elif (== state 1)
          (bind robots {alive_list(g)})
          (for enemy robots
            (if (not {G(robot, 'IsDead', 'enemy')})
              (bind speed {G(hunter, 'MoveSpeed', 'enemy')})
              (if (and (not {v('FoundScout')}) (== speed 320.0))
                {s('FoundScout','true')}
                {expect(f"(and (>= index 2) (== {G(robot,'MaxHealth','enemy')} 50.0))", 'scout_stats_loaded')})
              (if (and (not {v('FoundHeavy')}) (== speed 145.0))
                {s('FoundHeavy','true')}
                {expect(f"(and (>= index 3) (== {G(robot,'MaxHealth','enemy')} 125.0))", 'heavy_stats_loaded')})
              {F(robot, 'ReceiveProjectileDamage', self='enemy', IncomingDamage='500.0', Source=v('DamageSource'))}))
          (elif (== state 2)
            {expect(f"(and (== index 5) (== {d('RosterIndex')} 60))", 'victory_requires_all_five_waves')}
            {expect(f"(and (== {d('Remaining')} 0) (== {d('AliveCount')} 0))", 'victory_has_no_live_or_pending_robots')}
            {expect(f"(and {v('FoundScout')} {v('FoundHeavy')})", 'mixed_rosters_used')}
            (if (and {v('Passed')} ({N(g,'Contains','Utilities|String')} :SearchIn (Native|GetCommandLine)
                :Substring "-ChamberRestartCheck"))
              {s('Stage', '8')}
              {log(g, '"CHAMBER_VICTORY_AWAITING_R"')}
              (else {f('FinishTest')}))))))''')
    g = step
    has_capture_flag = (f'({N(g, "Contains", "Utilities|String")} :SearchIn (Native|GetCommandLine)'
                        ' :Substring "-ChamberCapture")')
    write(g, f'''(fn Step ()
      (bind now ({N(g, 'GetGameTimeinSeconds')}))
      (bind stage {v('Stage')})
      (if (> now 190.0)
        {expect('false', 'test_deadline')}
        {f('FinishTest')}
        (elif (== stage 0) (if (> now 1.4) {f('InitializeChecks')})
          (elif (and (== stage 1) (> now 1.90)) {f('CheckBounce')}
            (elif (and (== stage 2) (>= {d('WaveSpawned')} 1)) {f('CheckArrival', NextStage='3')}
              (elif (and (== stage 3) (>= {d('WaveSpawned')} 2)) {f('CheckArrival', NextStage='4')}
                (elif (and (== stage 4) (> now 11.0))
                  (if {has_capture_flag}
                    (Native|ExecuteConsoleCommand :Command "HighResShot 1600x900")
                    {s('Stage', '7')}
                    (else {f('BeginCombatCheck')}))
                  (elif (== stage 5) {f('CheckWaves')}
                    (elif (and (== stage 7) (> now 11.8)) {f('BeginCombatCheck')}
                      (elif (and (== stage 6) (> now 15.0))
                        {expect(f"(and {p('PlayerDead')} (== {d('WaveState')} 3))", 'defeat_when_player_dies')}
                        {expect(f"(== {d('WaveSpawned')} 4)", 'defeat_stops_new_spawns')}
                        {expect(f"(and (not {G(gate,'GateOpen', d('GateA'))}) (not {G(gate,'GateOpen', d('GateB'))}))", 'defeat_shuts_gates')}
                        {f('FinishTest')}))))))))))''')

    if not revise_own_tests:
        events = B.get_graph(test, 'EventGraph')
        write(events, f"(event EventTick (DeltaSeconds) {f('Step')})")
        boot = B.get_graph(test_mode, 'EventGraph')
        write(boot, f'''(event EventBeginPlay {instantiate(boot, test, 0, 0, 1000, 0)})''')
        graph_editor = unreal.BlueprintGraphEditor.get_graph_editor(boot)
        spawner = next(n for n in graph_editor.list_all_nodes() if n.get_class().get_name() == 'K2Node_SpawnActorFromClass')
        getter = graph_editor.add_get_member_variable_node('DefeatScenario')
        wire(getter, 'DefeatScenario', spawner, 'DefeatScenario')
    finish([test] if revise_own_tests else [test, test_mode, defeat_mode], 'test_blueprints')
    unreal.log('CHAMBER_TEST_GRAPHS_VERIFIED')


if __name__ == '__main__':
    build()
