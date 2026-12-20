"""Patch the shared Hunter Blueprint, preserving its variants and other graphs."""
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *


def build():
    hunter = load(PROGRESSION + '/BP_RA_HunterRobot')
    robot = load(ROBOT + '/BP_RA_TestRobot')
    player = load(GAME + '/BP_RA_PlayerCharacter')
    advance = B.get_graph(hunter, 'AdvanceRobotAI')
    refresh = B.get_graph(hunter, 'RefreshRobotPath')
    assert not unreal.BlueprintEditorLibrary.find_graph(hunter, 'FollowRobotPath'), 'Pursuit is already patched'
    assert 'LineTraceByChannel' in B.read_graph_dsl(advance), 'Unexpected pursuit graph'
    assert 'GetPathPoints' in B.read_graph_dsl(refresh), 'Unexpected path graph'
    backup([Path('Content/RicochetArena/Progression/BP_RA_HunterRobot.uasset')], 'robot_corner_pursuit')

    B.add_variable(hunter, 'PathWaypoints', 'Vector', container_type=ContainerType.ARRAY)
    B.add_variable(hunter, 'WaypointIndex', 'int')
    B.add_variable(hunter, 'AvoidanceDirection', 'Vector')
    B.add_variable(hunter, 'AvoidanceUntil', 'float')
    follow = fn(hunter, 'FollowRobotPath', [('Delta', 'float'), ('Now', 'float')])
    move = fn(hunter, 'MoveWithCornerSlide', [('Step', 'Vector')])
    B.compile_blueprint(hunter)

    def v(name):
        return V(hunter, name)

    def s(name, value):
        return S(hunter, name, value)

    def f(name, **args):
        return F(hunter, name, **args)

    def flat(g, value):
        return f'({N(g, "MakeVector")} :X (.x {value}) :Y (.y {value}))'

    def length(g, value):
        return f'({N(g,"VectorLength","Math|Vector")} :A {value})'

    def heading(g, value):
        return f'({N(g,"Normalize2D(Vector)","Math|Vector")} :A {value})'

    def turn(g, direction):
        here = f'({N(g,"GetActorLocation")})'
        return f'''(bind facing ({N(g,'FindLookatRotation')} :Start {here} :Target (+ {here} {direction})))
          ({N(g,'SetActorRotation')} :NewRotation ({N(g,'MakeRotator')} :Yaw (.yaw facing)))'''

    def sweep(g, displacement):
        return f'({N(g,"AddActorWorldOffset")} :DeltaLocation {displacement} :bSweep true)'

    break_hit = N(move, 'BreakHitResult')
    write(move, f'''(fn MoveWithCornerSlide (Step)
      (bind collision {sweep(move, 'Step')})
      (bind (blocking initial time distance location impact normal impactNormal physmat actor comp hitbone bone item element face traceStart traceEnd)
        ({break_hit} :Hit collision))
      (if blocking
        (bind wallNormal {heading(move, 'impactNormal')})
        (if (> {length(move, 'wallNormal')} 0.1)
          (bind remaining (* Step (- 1.0 time)))
          (bind slide ({N(move, 'ProjectVectorontoPlane','Math|Vector')} :V remaining :PlaneNormal wallNormal))
          (bind tangent ({N(move,'MakeVector')} :X (- 0.0 (.y wallNormal)) :Y (.x wallNormal)))
          (bind side ({N(move,'DotProduct','Math|Vector')} :A tangent :B slide))
          (bind sign (select (< side -0.02) -1.0 1.0))
          (bind offset (select (>= {length(move,'slide')} (* {length(move,'remaining')} 0.25))
            slide (* tangent (* sign {length(move,'remaining')}))))
          (bind slideHit {sweep(move, 'offset')})
          (bind (slideBlocked overlap slideTime slideDistance slideLocation slideImpact slideNormal slideImpactNormal
            slideMaterial slideActor slideComponent slideHitBone slideBone slideItem slideElement slideFace slideStart slideEnd)
            ({break_hit} :Hit slideHit))
          (if (and slideBlocked (< slideTime 0.25))
            (if {K('IsObjectValid', Object='actor')}
              (if ({N(move,'ActorHasTag')} :self actor :Tag "RicochetRobot")
                (bind escape (- wallNormal (* tangent sign)))
                {s('AvoidanceDirection', heading(move,'escape'))}
                {s('AvoidanceUntil',f"(+ ({N(move,'GetGameTimeInSeconds')}) 0.30)")}
                {s('NextPathTime','0.0')}))))
        (else {turn(move, 'Step')})))''')

    write(refresh, f'''(fn RefreshRobotPath ()
      {s('PathReady','false')}
      (bind target {v('TargetPlayer')})
      (if {K('IsObjectValid', Object='target')}
        (bind start ({N(refresh,'GetActorLocation')}))
        (bind end ({N(refresh,'GetActorLocation')} :self target))
        (bind path ({N(refresh,'FindPathtoLocationSynchronously','AI|Navigation')}
          :PathStart start :PathEnd end :PathfindingContext self))
        (if {K('IsObjectValid', Object='path')}
          (if ({N(refresh,'IsValid','AI|Navigation')} :self path)
            (bind points ({N(refresh,'GetPathPoints','Class|NavigationPath')} :self path))
            (if (> ({N(refresh,'Length','Utilities|Array')} :TargetArray points) 1)
              {s('PathWaypoints','points')}
              {s('WaypointIndex','1')}
              {s('PathReady','true')})))))''')

    get_point = N(follow, 'Get(acopy)', 'Utilities|Array')
    write(follow, f'''(fn FollowRobotPath (Delta Now)
      (if (< Now {v('AvoidanceUntil')})
        {sweep(follow, f"(* {v('AvoidanceDirection')} (* {v('MoveSpeed')} Delta))")}
        (return))
      (if (>= Now {v('NextPathTime')})
        {s('NextPathTime',f"(+ Now {v('PathRefreshInterval')})")}
        {f('RefreshRobotPath')})
      (if {v('PathReady')}
        (bind here ({N(follow,'GetActorLocation')}))
        {s('TargetWaypoint',f"({get_point} {v('PathWaypoints')} {v('WaypointIndex')})")}
        (bind offset (- {v('TargetWaypoint')} here))
        (bind flat {flat(follow, 'offset')})
        (bind distance {length(follow, 'flat')})
        (bind count ({N(follow,'Length','Utilities|Array')} :TargetArray {v('PathWaypoints')}))
        (if (and (<= distance 10.0) (< (+ {v('WaypointIndex')} 1) count))
          {s('WaypointIndex',f"(+ {v('WaypointIndex')} 1)")}
          (elif (> distance 0.5)
            (bind travel (* {v('MoveSpeed')} Delta))
            {f('MoveWithCornerSlide', Step=f"(* {heading(follow,'flat')} (select (< travel distance) travel distance))")}))))''')

    write(advance, f'''(fn AdvanceRobotAI (Delta)
      {s('IsPursuing','false')}
      (if (not {G(robot,'IsDead','self')})
        (bind p ({core.node(advance,'CastToBP_RA_PlayerCharacter')} :Object ({N(advance,'GetPlayerCharacter')}))
          (:then
            {s('TargetPlayer','p')}
            (if (and (not {G(player,'StealthActive','p')}) (not {G(player,'PlayerDead','p')}))
              {s('IsPursuing','true')}
              (bind now ({N(advance,'GetGameTimeInSeconds')}))
              (bind here ({N(advance,'GetActorLocation')}))
              (bind target ({N(advance,'GetActorLocation')} :self p))
              (bind offset (- target here))
              (bind flat {flat(advance, 'offset')})
              (bind distance {length(advance, 'flat')})
              (if (<= distance {v('AttackRange')})
                (bind (hit blocked) ({N(advance,'LineTraceByChannel','Collision')}
                  :Start here :End target :bTraceComplex false :bIgnoreSelf true))
                (if (not blocked)
                  (if (>= now {v('NextAttackTime')})
                    {s('NextAttackTime',f"(+ now {v('AttackInterval')})")}
                    {F(player,'ReceiveRobotDamage',self='p',Amount=v('AttackDamage'))})
                  (if (<= distance (* {v('AttackRange')} 0.70)) (return))))
              {f('FollowRobotPath', Delta='Delta', Now='now')}))
          (:CastFailed))))''')

    root = component(hunter, 'RobotCollision', inherited=True)
    assert isinstance(root, unreal.BoxComponent)
    assert not root.get_editor_property('can_ever_affect_navigation')
    finish([hunter], 'robot_corner_pursuit')
    unreal.log(f'AI_CORNER_PURSUIT_VERIFIED {hunter.generated_class().get_path_name()} {root.get_editor_property("box_extent")}')


if __name__ == '__main__':
    build()
