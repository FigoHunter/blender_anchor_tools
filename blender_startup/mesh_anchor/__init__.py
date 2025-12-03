from . import props, ops, panels
import bpy
from bpy.props import PointerProperty, CollectionProperty, IntProperty


bpy.utils.register_class(props.AnchorItem)
bpy.utils.register_class(props.AnchorSettings)

bpy.types.Scene.anchor_settings = PointerProperty(type=props.AnchorSettings)
bpy.types.Object.anchors = CollectionProperty(type=props.AnchorItem)
bpy.types.Object.active_anchor_index = IntProperty()

bpy.utils.register_class(ops.AnchorAddOperator)
bpy.utils.register_class(ops.AnchorRemoveOperator)
bpy.utils.register_class(ops.AnchorEditOperator)
bpy.utils.register_class(ops.AnchorExportOperator)
bpy.utils.register_class(panels.Extension_PT_Panel)
bpy.utils.register_class(panels.ANCHOR_UL_List)

ops.register_draw_handler()

def unregister():
    ops.unregister_draw_handler()

