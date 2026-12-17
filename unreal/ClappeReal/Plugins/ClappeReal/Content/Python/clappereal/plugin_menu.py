"""Tools > ClappeReal in the level editor's main menu."""
import unreal

ENTRIES = (
    ("scene", "Whole scene from video...", "The room and the sized, animated character, from one clip",
     "plugin_run.start('scene')"),
    ("room", "Room from video...", "The room's blockout and the film camera (Sequence 1)", "plugin_run.start('room')"),
    ("character", "Character from video...", "A character sized to the performer, animated (Sequence 2)",
     "plugin_run.start('character')"),
    ("animation", "Animation from video...", "Body animation on the mannequin (Sequence 3)",
     "plugin_run.start('animation')"),
    ("setup", "Set up stage 1...", "Install stage 1's Python environment with uv", "plugin_run.setup_stage1()"),
    ("settings", "Settings...", "The ClappeReal folder and the Stage 1 mode", "plugin_run.open_settings()"),
)


def register() -> None:
    menus = unreal.ToolMenus.get()
    menu = menus.find_menu("LevelEditor.MainMenu.Tools")
    if menu is None:
        unreal.log_warning("ClappeReal: the Tools menu was not found; the ClappeReal menu is not added")
        return
    menu.add_section("ClappeReal", "ClappeReal")
    for name, label, tip, call in ENTRIES:
        entry = unreal.ToolMenuEntry(name=f"ClappeReal_{name}", type=unreal.MultiBlockType.MENU_ENTRY)
        entry.set_label(label)
        entry.set_tool_tip(tip)
        entry.set_string_command(unreal.ToolMenuStringCommandType.PYTHON, "",
                                 f"from clappereal import plugin_run; {call}")
        menu.add_menu_entry("ClappeReal", entry)
    menus.refresh_all_widgets()
