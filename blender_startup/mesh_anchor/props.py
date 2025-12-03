import bpy
from bpy.props import ( BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty, FloatVectorProperty, IntVectorProperty, CollectionProperty )
from bpy.types import ( PropertyGroup )


class AnchorItem(PropertyGroup):
    name: StringProperty(name="Name", default="Anchor")
    face_index: IntProperty(name="Face Index", default=-1)
    barycentric_coords: FloatVectorProperty(name="Barycentric Coords", size=3)
    vertex_indices: IntVectorProperty(name="Vertex Indices", size=3)
    location: FloatVectorProperty(name="Location", size=3, subtype='TRANSLATION')

class AnchorSettings(PropertyGroup):
    font_size: IntProperty(name="Font Size", default=20, min=8, max=100)
    show_labels: BoolProperty(name="Show Labels", default=True)
    point_size: IntProperty(name="Point Size", default=8, min=1, max=50)

