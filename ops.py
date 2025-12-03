import bpy
import os
import pickle
import json
import numpy as np
import mathutils
import gpu
import blf
from gpu_extras.batch import batch_for_shader
from bpy_extras import view3d_utils
from bpy_extras.io_utils import ExportHelper
from bpy.props import StringProperty

from blender_figo import mesh as bmesh, collection as bcollection, scene as bscene
from blender_figo import objects as bobjects

BLENDER_COORD=np.array([[1,0,0],[0,0,-1],[0,1,0]])

def calculate_barycentric(p, a, b, c):
    v0 = b - a
    v1 = c - a
    v2 = p - a
    d00 = v0.dot(v0)
    d01 = v0.dot(v1)
    d11 = v1.dot(v1)
    d20 = v2.dot(v0)
    d21 = v2.dot(v1)
    denom = d00 * d11 - d01 * d01
    if denom == 0:
        return 0, 0, 0
    v = (d11 * d20 - d01 * d21) / denom
    w = (d00 * d21 - d01 * d20) / denom
    u = 1.0 - v - w
    return u, v, w

class AnchorAddOperator(bpy.types.Operator):
    bl_idname = "anchor.add"
    bl_label = "Add Anchor"
    
    def execute(self, context):
        obj = context.object
        if not obj:
            return {'CANCELLED'}
        item = obj.anchors.add()
        item.name = f"Anchor {len(obj.anchors)}"
        obj.active_anchor_index = len(obj.anchors) - 1
        return {'FINISHED'}

class AnchorRemoveOperator(bpy.types.Operator):
    bl_idname = "anchor.remove"
    bl_label = "Remove Anchor"
    
    @classmethod
    def poll(cls, context):
        return context.object and context.object.anchors
    
    def execute(self, context):
        obj = context.object
        idx = obj.active_anchor_index
        obj.anchors.remove(idx)
        if idx >= len(obj.anchors):
            obj.active_anchor_index = max(0, len(obj.anchors) - 1)
        return {'FINISHED'}

class AnchorEditOperator(bpy.types.Operator):
    bl_idname = "anchor.edit"
    bl_label = "Place Anchor"
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}
    
    def modal(self, context, event):
        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE'}:
            return {'PASS_THROUGH'}
        
        if event.type == 'MOUSEMOVE':
            self.update_anchor(context, event)
            return {'RUNNING_MODAL'}
        
        elif event.type == 'LEFTMOUSE':
            self.update_anchor(context, event)
            return {'FINISHED'}
        
        elif event.type in {'RIGHTMOUSE', 'ESC'}:
            return {'CANCELLED'}
        
        return {'RUNNING_MODAL'}
    
    def invoke(self, context, event):
        if not context.object or context.object.type != 'MESH':
            self.report({'WARNING'}, "Active object must be a Mesh")
            return {'CANCELLED'}
        
        self.obj = context.object
        self.anchor_idx = self.obj.active_anchor_index
        if self.anchor_idx < 0 or self.anchor_idx >= len(self.obj.anchors):
             return {'CANCELLED'}
             
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def update_anchor(self, context, event):
        region = context.region
        rv3d = context.region_data
        coord = event.mouse_region_x, event.mouse_region_y
        
        view_vector = view3d_utils.region_2d_to_vector_3d(region, rv3d, coord)
        ray_origin = view3d_utils.region_2d_to_origin_3d(region, rv3d, coord)
        
        matrix_inv = self.obj.matrix_world.inverted()
        ray_origin_obj = matrix_inv @ ray_origin
        view_vector_obj = matrix_inv.to_3x3() @ view_vector
        
        success, location, normal, face_index = self.obj.ray_cast(ray_origin_obj, view_vector_obj)
        
        if success:
            anchor = self.obj.anchors[self.anchor_idx]
            anchor.location = self.obj.matrix_world @ location
            anchor.face_index = face_index
            
            mesh = self.obj.data
            poly = mesh.polygons[face_index]
            
            v0 = mesh.vertices[poly.vertices[0]].co
            v1 = mesh.vertices[poly.vertices[1]].co
            v2 = mesh.vertices[poly.vertices[2]].co
            
            bary = calculate_barycentric(location, v0, v1, v2)
            
            if len(poly.vertices) > 3:
                 v3 = mesh.vertices[poly.vertices[3]].co
                 bary2 = calculate_barycentric(location, v0, v2, v3)
                 
                 def is_inside(b):
                     return all(c >= -0.001 for c in b)
                 
                 if not is_inside(bary) and is_inside(bary2):
                     anchor.vertex_indices = [poly.vertices[0], poly.vertices[2], poly.vertices[3]]
                     anchor.barycentric_coords = bary2
                 else:
                     anchor.vertex_indices = [poly.vertices[0], poly.vertices[1], poly.vertices[2]]
                     anchor.barycentric_coords = bary
            else:
                anchor.vertex_indices = [poly.vertices[0], poly.vertices[1], poly.vertices[2]]
                anchor.barycentric_coords = bary
            
            context.area.tag_redraw()

class AnchorExportOperator(bpy.types.Operator, ExportHelper):
    bl_idname = "anchor.export"
    bl_label = "Export Anchors"
    filename_ext = ".json"

    filter_glob: StringProperty(
        default="*.json",
        options={'HIDDEN'},
        maxlen=255,
    )

    def invoke(self, context, event):
        if context.object:
            self.filepath = context.object.name + ".json"
        return super().invoke(context, event)

    def execute(self, context):
        obj = context.object
        if not obj:
            return {'CANCELLED'}
        
        data = []
        for anchor in obj.anchors:
            data.append({
                "name": anchor.name,
                "face_index": anchor.face_index,
                "barycentric_coords": list(anchor.barycentric_coords),
                "vertex_indices": list(anchor.vertex_indices),
                "location": list(anchor.location)
            })
            
        with open(self.filepath, 'w') as f:
            json.dump(data, f, indent=4)
            
        return {'FINISHED'}

_draw_handle = None

def draw_anchors_callback():
    obj = bpy.context.object
    if not obj or obj.type != 'MESH' or not hasattr(obj, "anchors"):
        return
    
    scene = bpy.context.scene
    if not hasattr(scene, "anchor_settings"):
        return
    settings = scene.anchor_settings
    
    points = []
    active_point = None
    labels = []
    
    for i, anchor in enumerate(obj.anchors):
        if i == obj.active_anchor_index:
            active_point = anchor.location
            labels.append((anchor.location, anchor.name, True))
        else:
            points.append(anchor.location)
            labels.append((anchor.location, anchor.name, False))
            
    shader = gpu.shader.from_builtin('3D_UNIFORM_COLOR')
    
    # Enable depth test so points are occluded by geometry
    gpu.state.depth_test_set('LESS_EQUAL')
    gpu.state.depth_mask_set(False) # Don't write to depth buffer
    
    if points:
        batch = batch_for_shader(shader, 'POINTS', {"pos": points})
        shader.bind()
        shader.uniform_float("color", (1, 0, 0, 1)) # Red for others
        gpu.state.point_size_set(settings.point_size)
        batch.draw(shader)
        
    if active_point:
        batch_active = batch_for_shader(shader, 'POINTS', {"pos": [active_point]})
        shader.bind()
        shader.uniform_float("color", (0, 1, 0, 1)) # Green for active
        gpu.state.point_size_set(settings.point_size + 2)
        batch_active.draw(shader)
        
    gpu.state.depth_test_set('NONE')
    
    if settings.show_labels:
        font_id = 0
        blf.size(font_id, settings.font_size, 72)
        
        region = bpy.context.region
        rv3d = bpy.context.region_data
        
        for loc, text, is_active in labels:
            coord_2d = view3d_utils.location_3d_to_region_2d(region, rv3d, loc)
            if coord_2d:
                blf.position(font_id, coord_2d[0] + 10, coord_2d[1], 0)
                if is_active:
                    blf.color(font_id, 0, 1, 0, 1)
                else:
                    blf.color(font_id, 1, 1, 1, 1)
                blf.draw(font_id, text)

def register_draw_handler():
    global _draw_handle
    if _draw_handle is None:
        _draw_handle = bpy.types.SpaceView3D.draw_handler_add(draw_anchors_callback, (), 'WINDOW', 'POST_VIEW')

def unregister_draw_handler():
    global _draw_handle
    if _draw_handle is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_draw_handle, 'WINDOW')
        _draw_handle = None

