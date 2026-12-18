import os

import bpy

from . import jobs


class ClappeRealPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    folder: bpy.props.StringProperty(name="ClappeReal folder", subtype="DIR_PATH",
                                     description="Your clone of the ClappeReal repo (stage 1 runs from its scene/ folder)")
    output_folder: bpy.props.StringProperty(name="Output folder", subtype="DIR_PATH",
                                            default=os.path.join(os.path.expanduser("~"), "Documents", "ClappeReal"),
                                            description="Where stage 1's files go, one folder per run")

    def draw(self, context):
        col = self.layout.column()
        col.prop(self, "folder")
        col.prop(self, "output_folder")
        problem = jobs.check_folder(bpy.path.abspath(self.folder))
        col.label(text=problem or "Ready: stage 1 can run.", icon="ERROR" if problem else "CHECKMARK")


def get_prefs(context):
    return context.preferences.addons[__package__].preferences
