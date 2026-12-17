"""Bind only the interactive level to the simulation. Keep earlier study assets standalone."""

import unreal as u

levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
name = "/Game/Hall/L_Gallery"
assert levels.load_level(name)
world = editor.get_editor_world()
settings = world.get_world_settings()
cls = u.load_class(None, "/Script/Afterform.LabGameMode")
assert cls
settings.set_editor_property("default_game_mode", cls)
assert settings.get_editor_property("default_game_mode") == cls
assert levels.save_current_level()
assert levels.load_level("/Game/Studio/L_Torso")
settings = editor.get_editor_world().get_world_settings()
assert settings.get_editor_property("default_game_mode") != cls
assert levels.load_level(name)
assert editor.get_editor_world().get_world_settings().get_editor_property("default_game_mode") == cls
print("AF PASS independent study and playable level")
