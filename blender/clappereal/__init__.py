"""ClappeReal for Blender: File > ClappeReal runs stage 1 on a film clip and builds the scene."""
import bpy

from . import ops, prefs

classes = (prefs.ClappeRealPreferences,) + ops.classes


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.TOPBAR_MT_file.append(ops.menu_entry)
    bpy.app.handlers.load_pre.append(ops.on_load_pre)


def unregister():
    ops.stop_active()
    if ops.on_load_pre in bpy.app.handlers.load_pre:
        bpy.app.handlers.load_pre.remove(ops.on_load_pre)
    bpy.types.TOPBAR_MT_file.remove(ops.menu_entry)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
