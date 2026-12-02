"""Author the chamber's two animated shutters and finite five-wave run."""
import sys
from pathlib import Path
import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *


ROSTERS = (
    '00000000',
    '0010100101',
    '010210102011',
    '12102120101210',
    '2121202120121202',
)


def configure_audio_listener(director):
    g = B.get_graph(director, 'UpdateRun')
    e = unreal.BlueprintGraphEditor.get_graph_editor(g)
    nodes = e.list_all_nodes()
    assert not [n for n in nodes if 'Set Audio Listener Attenuation Override' in n.get_node_title()]
    source = next(n for n in nodes if n.get_node_title().replace(' ', '') == 'SetRunPlayer')
    override = e.add_call_function_node('/Script/Engine.PlayerController:SetAudioListenerAttenuationOverride')
    root = e.add_call_function_node('/Script/Engine.Actor:K2_GetRootComponent')
    player = e.add_get_member_variable_node('RunPlayer')
    controller = B.create_node(g, N(g, 'GetPlayerController', 'Game'), unreal.IntPoint(920, 180))
    for node, x, y in ((override, 1250, 40), (root, 1090, 280), (player, 950, 330)):
        assert node
        node.set_node_pos(unreal.IntPoint(x, y))
    wire(player, 'RunPlayer', root, 'self')
    wire(root, 'ReturnValue', override, 'AttachToComponent')
    wire(controller, 'ReturnValue', override, 'self')
    splice(source, 'then', override)


def write_spawn_graphs(director, robots, spawn, advance):
    slots = V(director, 'SpawnPoints')
    current = V(director, 'SpawnCursor')
    roster = V(director, 'Roster')
    index = V(director, 'RosterIndex')
    write(advance, f'''(fn AdvanceSpawnCursor ()
      (bind next (+ {current} 1))
      (bind slots ({N(advance, 'Length', 'Utilities|Array')} :TargetArray {slots}))
      {S(director, 'SpawnCursor', '(select (< next slots) next 0)')})''')

    def spawn_statement(bp):
        return f'''(bind robot ({N(spawn, 'SpawnActorfromClass')}
          :Class "{bp.generated_class().get_path_name()}"
          :SpawnTransform ({N(spawn, 'MakeTransform')} :Location location
            :Rotation ({N(spawn, 'MakeRotator')} :Yaw 180.0))
          :CollisionHandlingOverride "AdjustIfPossibleButDontSpawnIfColliding"))
        {F(director, 'AdvanceSpawnCursor')}
        {F(director, 'RecordSpawn', Robot='robot')}'''

    get = N(spawn, 'Get(acopy)', 'Utilities|Array')
    write(spawn, f'''(fn TrySpawnEnemy ()
      (bind slots ({N(spawn, 'Length', 'Utilities|Array')} :TargetArray {slots}))
      (if (> slots 0)
        (bind location ({get} {slots} {current}))
        (bind role ({get} {roster} {index}))
        (if (== role 0) {spawn_statement(robots[0])}
          (elif (== role 1) {spawn_statement(robots[1])}
            (else {spawn_statement(robots[2])})))))''')


def build_gate():
    gate = make('BP_RA_ServiceGate', unreal.Actor)
    lift = core.A.add_component(gate, unreal.SceneComponent.static_class(), 'Lift')
    lift.set_editor_property('relative_location', unreal.Vector(0, 0, 123))
    lift.set_editor_property('mobility', unreal.ComponentMobility.MOVABLE)

    def part(parent, name, size, offset, material):
        mesh = core.mesh(parent, name, 'Cube', tuple(v / 100 for v in size), offset)
        mesh.set_material(0, existing(f'{ART}/M_RA_{material}'))
        mesh.set_editor_property('can_ever_affect_navigation', False)
        return mesh

    part(lift, 'Shutter', (27, 429, 244), (0, 0, 0), 'GatePanel')
    for z in range(-96, 116, 35):
        part(lift, f'Rib{z + 96}', (8, 413, 6), (-16, 0, z), 'Frame')
    part(lift, 'KickPlate', (9, 390, 24), (-17, 0, -103), 'Galvanized')
    part(lift, 'Lock', (15, 103, 55), (-18, 0, 9), 'Frame')
    part(lift, 'LockLamp', (7, 62, 11), (-28, 0, 13), 'Amber')
    part(gate, 'IdleStrip', (8, 149, 6), (-41, 0, 265), 'Cyan')
    active = part(gate, 'ActiveStrip', (8, 149, 6), (-42, 0, 265), 'Amber')
    active.set_editor_property('visible', False)
    var(gate, 'GateOpen', 'bool', False)
    var(gate, 'LiftHeight', 'float', 123.0)
    request = fn(gate, 'SetGateOpen', [('Enabled', 'bool')])
    animate = fn(gate, 'MoveShutter', [('Delta', 'float')])
    B.compile_blueprint(gate)
    here = f'({N(request, "GetActorLocation")})'
    write(request, f'''(fn SetGateOpen (Enabled)
      (if (not (== Enabled {V(gate, 'GateOpen')}))
        {S(gate, 'GateOpen', 'Enabled')}
        ({N(request, 'SetVisibility', 'Rendering')} :self {V(gate, 'ActiveStrip')} :bNewVisibility Enabled)
        {sound_call(request, 'Gate', here, .77, '(select Enabled 1.0 0.78)')}))''')
    write(animate, f'''(fn MoveShutter (Delta)
      (bind goal (select {V(gate, 'GateOpen')} 381.0 123.0))
      (bind lift {V(gate, 'LiftHeight')})
      (if (not (== goal lift))
        (bind height ({N(animate, 'FInterpto', 'Math|Interpolation')}
          :Current lift :Target goal :DeltaTime Delta :InterpSpeed 6.0))
        {S(gate, 'LiftHeight', 'height')}
        ({N(animate, 'SetRelativeLocation', 'Transformation')} :self {V(gate, 'Lift')}
          :NewLocation ({N(animate, 'MakeVector')} :Z {V(gate, 'LiftHeight')}))))''')
    events = B.get_graph(gate, 'EventGraph')
    write(events, f"(event EventTick (DeltaSeconds) {F(gate, 'MoveShutter', Delta='DeltaSeconds')})")
    return gate


def build_director(gate):
    player = load(GAME + '/BP_RA_PlayerCharacter')
    load(PROGRESSION + '/BP_RA_HunterRobot')
    robots = [load(BASE + '/BP_RA_' + role) for role in ('Patrol', 'Scout', 'Heavy')]
    director = make('BP_RA_WaveDirector', unreal.Actor)
    defaults = (
        ('WaveIndex', 'int', 0), ('WaveState', 'int', 0), ('WaveBudget', 'int', 0),
        ('WaveSpawned', 'int', 0), ('Remaining', 'int', 0), ('AliveCount', 'int', 0),
        ('RosterIndex', 'int', 0), ('SpawnCursor', 'int', 0),
        ('NextAction', 'float', 0.0), ('NextPoll', 'float', 0.0),
        ('WarmupSeconds', 'float', 4.0), ('IntermissionSeconds', 'float', 8.0),
    )
    for name, kind, value in defaults:
        var(director, name, kind, value)
    for name, cls in [('GateA', gate.generated_class()), ('GateB', gate.generated_class()),
                      ('RunPlayer', player.generated_class())]:
        objvar(director, name, cls)
        if name != 'RunPlayer':
            unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(director, name, True)
    for name, kind in [('Roster', 'int'), ('WaveSizes', 'int'), ('SpawnPoints', 'Vector')]:
        B.add_variable(director, name, kind, container_type=ContainerType.ARRAY)
    unreal.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(director, 'SpawnPoints', True)
    gates = fn(director, 'OpenGates', [('Enabled', 'bool')])
    begin = fn(director, 'BeginWave', [('Now', 'float')])
    clear = fn(director, 'FinishWave', [('Now', 'float')])
    spawn = fn(director, 'TrySpawnEnemy')
    record = fn(director, 'RecordSpawn', [('Robot', unreal.Actor)])
    advance = fn(director, 'AdvanceSpawnCursor')
    update = fn(director, 'UpdateRun')
    B.compile_blueprint(director)
    edit_variable(director, 'Roster', [int(role) for roster in ROSTERS for role in roster])
    edit_variable(director, 'WaveSizes', list(map(len, ROSTERS)))

    def d(name):
        return V(director, name)

    def s(name, value):
        return S(director, name, value)

    def f(name, **args):
        return F(director, name, **args)

    def at(g, array, index):
        return f'({N(g, "Get(acopy)", "Utilities|Array")} {d(array)} {index})'

    def length(g, array):
        return f'({N(g, "Length", "Utilities|Array")} :TargetArray {array})'

    write(gates, f'''(fn OpenGates (Enabled)
      (if {K('IsObjectValid', Object=d('GateA'))} {F(gate, 'SetGateOpen', self=d('GateA'), Enabled='Enabled')})
      (if {K('IsObjectValid', Object=d('GateB'))} {F(gate, 'SetGateOpen', self=d('GateB'), Enabled='Enabled')}))''')
    write(begin, f'''(fn BeginWave (Now)
      (bind index {d('WaveIndex')})
      {s('WaveBudget', at(begin, 'WaveSizes', 'index'))}
      {s('WaveIndex', '(+ index 1)')}
      {s('WaveSpawned', '0')}
      {s('AliveCount', '0')}
      {s('Remaining', d('WaveBudget'))}
      {s('WaveState', '1')}
      {s('NextAction', '(+ Now 0.95)')}
      {f('OpenGates', Enabled='true')})''')
    write(clear, f'''(fn FinishWave (Now)
      {f('OpenGates', Enabled='false')}
      (if (>= {d('WaveIndex')} {length(clear, d('WaveSizes'))})
        {s('WaveState', '2')}
        {sound_call(clear, 'Victory', volume=.85)}
        (else
          {s('WaveState', '0')}
          {s('NextAction', '(+ Now ' + d('IntermissionSeconds') + ')')}
          {sound_call(clear, 'WaveClear', volume=.69)})))''')
    write(record, f'''(fn RecordSpawn (Robot)
      (if {K('IsObjectValid', Object='Robot')}
        {s('WaveSpawned', f"(+ {d('WaveSpawned')} 1)")}
        {s('RosterIndex', f"(+ {d('RosterIndex')} 1)")}
        {s('AliveCount', f"(+ {d('AliveCount')} 1)")}))''')
    write_spawn_graphs(director, robots, spawn, advance)

    hunter_class = f'"{PROGRESSION}/BP_RA_HunterRobot.BP_RA_HunterRobot_C"'
    cast = core.node(update, 'CastToBP_RA_PlayerCharacter')
    controller = N(update, 'GetPlayerController', 'Game')
    write(update, f'''(fn UpdateRun ()
      (bind now ({N(update, 'GetGameTimeinSeconds')}))
      (bind state {d('WaveState')})
      (if (== state 2)
        (bind controller ({controller}))
        (if ({N(update, 'WasInputKeyJustPressed')} :self controller :Key "(KeyName=R)")
          ({N(update, 'OpenLevel(byName)')} :LevelName ({N(update, 'GetCurrentLevelName')})))
        (elif (and (< state 2) (>= now {d('NextPoll')}))
          {s('NextPoll', '(+ now 0.20)')}
          (if (not {K('IsObjectValid', Object=d('RunPlayer'))})
            (bind player ({cast} :Object ({N(update, 'GetPlayerCharacter')}))
              (:then {s('RunPlayer', 'player')}) (:CastFailed)))
          (bind player {d('RunPlayer')})
          (if {K('IsObjectValid', Object='player')}
            (if {G(player, 'PlayerDead', 'player')}
              {s('WaveState', '3')}
              {f('OpenGates', Enabled='false')}
              {sound_call(update, 'Defeat', volume=.75)}
              (elif (== state 0)
                (if (>= now {d('NextAction')}) {f('BeginWave', Now='now')})
                (else
                  (bind actors ({N(update, 'GetAllActorsOfClass')} :ActorClass {hunter_class}))
                  (bind live {length(update, 'actors')})
                  (bind unspawned (- {d('WaveBudget')} {d('WaveSpawned')}))
                  {s('AliveCount', 'live')}
                  {s('Remaining', '(+ live unspawned)')}
                  (if (and (== unspawned 0) (== live 0))
                    {f('FinishWave', Now='now')}
                    (elif (and (> unspawned 0) (and (< live (select (>= {d('WaveIndex')} 4) 6 4))
                                                    (>= now {d('NextAction')})))
                      {s('NextAction', f"(+ now (select (== {d('WaveIndex')} 1) 1.40 1.05))")}
                      {f('TrySpawnEnemy')})))))))))''')
    configure_audio_listener(director)
    events = B.get_graph(director, 'EventGraph')
    time = N(events, 'GetGameTimeInSeconds')
    write(events, f'''(event EventBeginPlay {s('NextAction', f"(+ ({time}) {d('WarmupSeconds')})")})
      (event EventTick (DeltaSeconds) {f('UpdateRun')})''')
    return director


def build():
    assert not ASSET_EDITOR.does_asset_exist(BASE + '/BP_RA_WaveDirector')
    for name in ('Patrol', 'Scout', 'Heavy'):
        assert ASSET_EDITOR.does_asset_exist(BASE + '/BP_RA_' + name)
    gate = build_gate()
    director = build_director(gate)
    finish([gate, director], 'waves_blueprints')
    unreal.log('CHAMBER_WAVES_VERIFIED')


if __name__ == '__main__':
    build()
