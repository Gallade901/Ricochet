"""Project pursuit goals onto navigation and exclude lamp bases from walkable paths.

Use the editor commandlet override
-ini:Engine:[/Script/NavigationSystem.NavigationSystemV1]:bAutoCreateNavigationData=False
so the map uses a fresh runtime navigation build.
"""
import sys
from pathlib import Path

import unreal

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chamber_common import *
from build_chamber_map import Chamber
from finish_chamber_perimeter import set_blocking


def build():
    hunter = load(PROGRESSION + '/BP_RA_HunterRobot')
    refresh = B.get_graph(hunter, 'RefreshRobotPath')
    before = B.read_graph_dsl(refresh)
    assert 'GetPathPoints' in before and 'ProjectPointToNavigation' not in before
    levels = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    assert levels.load_level(LEVEL)
    chamber = Chamber()
    actors = chamber.actors.get_all_level_actors()
    lamps = [a for a in actors if a.get_actor_label() == 'Work lamp base']
    assert len(lamps) == 2
    assert not any(a.get_actor_label() == 'Work lamp walkaround' for a in actors)
    backup([Path('Content/RicochetArena/Chamber/Lvl_BallisticsChamber.umap'),
            Path('Content/RicochetArena/Progression/BP_RA_HunterRobot.uasset')], 'lamp_and_crate')

    NATIVE['ProjectNavPoint'] = '/Script/NavigationSystem.NavigationSystemV1:K2_ProjectPointToNavigation'
    write(refresh, f'''(fn RefreshRobotPath ()
      {S(hunter,'PathReady','false')}
      (bind target {V(hunter,'TargetPlayer')})
      (if {K('IsObjectValid', Object='target')}
        (bind start ({N(refresh,'GetActorLocation')}))
        (bind end ({N(refresh,'GetActorLocation')} :self target))
        (bind (ground found) (Native|ProjectNavPoint :Point end
          :QueryExtent ({N(refresh,'MakeVector')} :X 280.0 :Y 280.0 :Z 260.0)))
        (if found
          (bind path ({N(refresh,'FindPathtoLocationSynchronously','AI|Navigation')}
            :PathStart start :PathEnd ground :PathfindingContext self))
          (if {K('IsObjectValid', Object='path')}
            (if ({N(refresh,'IsValid','AI|Navigation')} :self path)
              (bind points ({N(refresh,'GetPathPoints','Class|NavigationPath')} :self path))
              (if (> ({N(refresh,'Length','Utilities|Array')} :TargetArray points) 1)
                {S(hunter,'PathWaypoints','points')}
                {S(hunter,'WaypointIndex','1')}
                {S(hunter,'PathReady','true')}))))))''')
    B.compile_blueprint(hunter, warnings_as_errors=True)
    chamber.folder = 'Prop navigation'
    for lamp in lamps:
        set_blocking(lamp)
        p = lamp.get_actor_location()
        yaw = lamp.get_actor_rotation().yaw
        volume = chamber.actor(unreal.NavModifierVolume, 'Work lamp walkaround', (p.x, p.y, 37), yaw=yaw)
        volume.set_actor_scale3d(unreal.Vector(.76, .54, .88))
        volume.set_area_class(unreal.NavAreaNull.static_class())
    for actor in actors:
        if isinstance(actor, unreal.RecastNavMesh):
            assert chamber.actors.destroy_actor(actor)
    assert levels.save_current_level()
    assert not any(isinstance(a, unreal.RecastNavMesh) for a in chamber.actors.get_all_level_actors())
    finish([hunter], 'chamber_prop_pursuit')
    unreal.log('CHAMBER_PROP_PURSUIT_VERIFIED lamps=2')


if __name__ == '__main__':
    build()
