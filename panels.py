import bpy

class ANCHOR_UL_List(bpy.types.UIList):
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        if self.layout_type in {'DEFAULT', 'COMPACT'}:
            layout.prop(item, "name", text="", emboss=False, icon_value=icon)
        elif self.layout_type == 'GRID':
            layout.alignment = 'CENTER'
            layout.label(text="", icon_value=icon)

class Extension_PT_Panel(bpy.types.Panel):
    bl_label = "Anchor Tools"
    bl_idname = "EXTENSION_PT_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Anchor"

    def draw(self, context):
        layout = self.layout
        obj = context.object
        scene = context.scene
        settings = scene.anchor_settings
        
        layout.prop(settings, "show_labels")
        layout.prop(settings, "font_size")
        layout.prop(settings, "point_size")
        
        if not obj:
            layout.label(text="Select an object")
            return
            
        row = layout.row()
        row.template_list("ANCHOR_UL_List", "", obj, "anchors", obj, "active_anchor_index")
        
        col = row.column(align=True)
        col.operator("anchor.add", icon='ADD', text="")
        col.operator("anchor.remove", icon='REMOVE', text="")
        col.operator("anchor.export", icon='EXPORT', text="Export Anchors")
        
        if obj.anchors and obj.active_anchor_index >= 0 and len(obj.anchors) > obj.active_anchor_index:
            item = obj.anchors[obj.active_anchor_index]
            layout.separator()
            layout.label(text="Selected Anchor:")
            layout.prop(item, "name")
            layout.prop(item, "location")
            layout.prop(item, "face_index")
            layout.prop(item, "barycentric_coords")
            layout.prop(item, "vertex_indices")
            
            layout.operator("anchor.edit", text="Place Anchor")