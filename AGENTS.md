# Ricochet Arena

## Technical rules
- Unreal Engine 5.8 only. Runtime gameplay exclusively in Blueprints.
- No project C++ and no third-party C++ plugins. Built-in Unreal editor plugins are permitted.
- Python is editor automation and MCP infrastructure only, never runtime gameplay.
- Prefer official Unreal Python APIs. Never edit binary .uasset files directly.
- Before destructive changes or modification of existing assets/configuration, create a backup or Git commit.
- Do not overwrite existing assets automatically. Preserve user changes.
- A generated Python file is not a created Blueprint. Verify execution, saved asset, generated class, component data and editor errors.
- Do not claim Blueprint graphs exist unless inspected/verified in the editor.
- Do not implement the full game until automation works and the first test Blueprint is created.

## Planned Blueprint architecture (not implemented)
Content root: /Game/RicochetArena.
- Core/BP_RA_GameMode: run state; victory after five completed waves; defeat on player death.
- Core/BP_WaveManager: wave index 1..5, spawn budget, living enemy count, rising difficulty.
- Player/BP_PlayerCharacter and BP_PlayerController: top-down movement and aim.
- Enemies/BP_Robot: health, AI, damage, chip drop on destruction.
- Weapons/BP_Weapon and Projectiles/BP_RicochetProjectile: firing and projectile movement.
- Projectile starts with HasRicocheted=false; qualifying wall hit sets true. Robot damage only when true.
- Arena/BP_RicochetWall: identifies surfaces eligible for ricochet.
- Pickups/BP_Microchip: collectible upgrade currency.
- Upgrades/BP_UpgradeTerminal: spend chips on weapon upgrades.
- UI: health, chips, wave number, win/lose state.
- Interfaces/components: damage interface; health and weapon stats components as needed.
Setting: abandoned science-fiction experimental ricochet weapons test arena.

## Automation
- MCP entry: Tools/ue_mcp.py, stdio, project .venv Python.
- create_blueprint_script writes scripts only; list_editor_scripts lists and parses them.
- Scripts live in Tools/editor_scripts; inspect before running in Unreal Editor.
- Test Blueprint uses StaticMeshActor (Actor subclass) and engine Cube mesh, no gameplay graph.
- Run Tools/verify_mcp.py for real stdio initialization, tool discovery and calls.
- Unreal verification evidence: Saved/Automation/BP_TestCube.json plus editor log.
- .codex/config.toml contains machine-specific absolute paths. Restart Codex after configuration.

## Implemented core mechanics
- Runtime Blueprints: /Game/RicochetArena/CoreMechanics. See Tools/CORE_MECHANICS.md.
- Player: WASD via CharacterMovement, mouse aim, held-LMB fire, Microchips balance.
- Projectile: swept sphere, planar ProjectileMovement, no gravity, 6s lifespan, max 8 ricochets.
- Only RicochetWall-tagged actors enable HasRicocheted. GetRobotDamage returns zero until then.
- Microchip: automatic player overlap, Collected guard, per-instance Value.
- HUD displays controls and resources; GameMode assigns player, controller and HUD.
- Lvl_RicochetPrototype is the original gameplay prototype. The current startup map is Lvl_BallisticsChamber.
- Lvl_CoreAutomation and BP_RA_CoreRuntimeTest are tests; the test map quits automatically.
- Test robot health, ricochet-gated damage and death are implemented. Chip drops, waves and upgrades remain pending.

## Core automation safeguards
- build_core_mechanics.py uses Epic EditorToolset and official BlueprintGraphEditor APIs.
- EditorToolset is enabled only by automation command line. Runtime is Blueprint only.
- Authoring scripts refuse to overwrite saved assets; do not rerun against existing assets.
- Tools/test_core_runtime.ps1 repeats actual gameplay checks.
- Evidence: Saved/Automation/CoreMechanics and Saved/Logs/CoreRuntime.log.
- Back up existing assets before modifications, compile graphs and run relevant checks.

## Implemented test robot
- /Game/RicochetArena/Robot/BP_RA_TestRobot is placed once in Lvl_RicochetPrototype at (-350,250,85).
- Stationary primitive robot model, MaxHealth 100, CurrentHealth, IsDead and screen-space WBP_RA_RobotHealth.
- The robot is a WorldDynamic Actor with blocking collision, not a Pawn ignored by projectiles.
- Projectile RegisterWallHit retains wall bounce logic and applies damage to RicochetRobot-tagged actors only after GetRobotDamage > 0.
- Robot ReceiveAnyDamage independently checks the projectile source and ricochet state; clamps damage and health; ignores hits after death.
- ImpactConsumed prevents repeat damage per projectile impact. Default damage is 25 (four bounced hits to kill).
- Die disables collision, calls HandleRobotDestroyed, and removes the actor after one second.
- ChipDropValue is reserved for future drops; no chip drop is implemented.
- Tools/test_robot_runtime.ps1 repeats 13 gameplay checks. Existing 12 core gameplay checks also pass.
- Robot authoring requires built-in EditorToolset and UMGToolSet only during automation; no runtime Python dependency.
- Robot build/placement scripts back up existing projectile and map files before editor-based modification.
- Evidence: Saved/Automation/Robot and Saved/Logs/RobotRuntime.log; usage: Tools/TEST_ROBOT.md.

## Implemented shop, pursuit AI and phase ability
- See Tools/PROGRESSION.md. Runtime remains Blueprint-only; built-in editor toolsets are authoring dependencies only.
- Tab opens WBP_RA_UpgradeShop; a modal pause with a Close/Continue button and input restoration.
- Currency is Microchips. Damage +10 and shot interval x0.85 each start at 30 chips and increase by 5 per level. Separate levels are capped at 8.
- The phase ability is purchased once for 40 points. E activates for 5 game seconds, with 30 seconds between starts.
- Phase replaces body/weapon materials with translucent M_RA_Phase, restores originals, and disables robot pursuit/attacks.
- Player has 100 HP, guarded ReceiveRobotDamage and a death state; R restarts the level. Progress is per run.
- BP_RA_HunterRobot inherits BP_RA_TestRobot, with NavMesh paths, swept movement and melee LOS checks.
- Hunter collision is 30x30x80 at root Z85, clears the floor and does not affect navigation generation.
- Hunter death drops one BP_RA_Microchip with Value=5 initialized before overlap. Value is ExposeOnSpawn.
- The legacy BP_RA_RobotDirector on Lvl_RicochetPrototype starts at 3s, spawns every 4s, caps live hunters at 6, stops after player death.
- Dynamic navigation is configured in DefaultEngine.ini; prototype has a NavMeshBoundsVolume.
- Player input, aiming, ricochet rules and robot damage behavior are shared with the chamber. The chamber update adds mesh and sound feedback.
- New assets: /Game/RicochetArena/Progression. Test map Lvl_ProgressionAutomation auto-quits.
- Tools/test_progression_runtime.ps1 passes 40 gameplay checks, alongside the existing 12 core and 13 robot checks.
- Authoring generators refuse existing assets; inspect and back up before subsequent changes. Do not rerun a generator over saved player features.
- Backups: Saved/AutomationBackups/Progression_20261110_203909 and per-stage Progression* directories.
- Evidence: Saved/Automation/Progression and Saved/Logs/ProgressionRuntime.log.

## Ballistics chamber
- Startup map: /Game/RicochetArena/Chamber/Lvl_BallisticsChamber. The whole run stays in this map.
- BP_RA_WaveDirector runs five waves of 8, 10, 12, 14 and 16 robots. It alternates four spawn points between two animated service gates. Up to four robots are active in waves 1–3 and up to six in waves 4–5.
- Patrols have 50 HP and move at 170 cm/s. Scouts start in wave 2 with 50 HP and 320 cm/s. Heavies start in wave 3 with 125 HP, 145 cm/s and higher melee damage.
- Two angled interior reflectors and the perimeter carry RicochetWall tags. Floor and decorative meshes are excluded. Both service lanes are connected to the room by NavMesh.
- The chamber HUD shows wave, remaining enemies, player HP, chips and phase timer. Tab opens the existing shop. R restarts after either result.
- Original procedural models and audio are stored in Chamber/Art and Chamber/Audio. Tools/editor_scripts/chamber_sources.py generates the import sources. The player meshes use standard static meshes so the translucent phase material can render.
- Tools/test_chamber_runtime.ps1 runs victory and defeat checks on the actual map using opt-in test GameModes. The normal GameMode has no dependency on the test actor. Evidence is in Saved/Automation/Chamber and Saved/Logs/ChamberRuntime*.log.
- Chamber authoring scripts are for new assets. Backups of shared combat assets and startup configuration are in Saved/AutomationBackups/Chamber_*.
