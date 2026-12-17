"""ClappeReal for Blender: File > ClappeReal runs stage 1 on a film clip and builds the scene."""
import bpy

from . import prefs

classes = (prefs.ClappeRealPreferences,)


def register():
    for c in classes:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
