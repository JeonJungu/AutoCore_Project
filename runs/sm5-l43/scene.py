"""Local Blender scene for the SM5 exterior review."""
from pathlib import Path
import bpy
from mathutils import Vector
from cad.blender import load

ROOT = Path(__file__).resolve().parent


def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat('-Z','Y').to_euler()


def studio_material(name, rgb, metallic=0, roughness=.35):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = (*rgb,1)
    shader = material.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*rgb,1)
    shader.inputs['Metallic'].default_value = metallic
    shader.inputs['Roughness'].default_value = roughness
    return material


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    load(ROOT / 'transfer.glb')
    materials={}
    for obj in [o for o in scene.objects if o.type=='MESH']:
        obj.data.calc_loop_triangles()
        materials[obj.name]=len(obj.data.loop_triangles)
    print('Vehicle tessellation:',sum(materials.values()),'triangles over',len(materials),'meshes',flush=True)
    assert 2000 < sum(materials.values()) < 100000
    paint=studio_material('SM5 | black pearl',(.012,.014,.020),.37,.32)
    shader=paint.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Coat Weight'].default_value=.22
    shader.inputs['Coat Roughness'].default_value=.29
    shader.inputs['Specular IOR Level'].default_value=.28
    glass=studio_material('SM5 | tinted glazing',(.012,.022,.034),.04,.29)
    glass.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.16
    chrome=studio_material('SM5 | plated trim',(.57,.62,.68),.80,.25)
    alloy=studio_material('SM5 | silver alloy',(.51,.54,.59),.52,.34)
    rubber=studio_material('SM5 | tyre rubber',(.021,.025,.027),0,.70)
    lens=studio_material('SM5 | lamp reflector',(.24,.30,.38),.47,.29)
    for obj in [o for o in scene.objects if o.type=='MESH']:
        name=obj.name
        if name.startswith(('Body |','Painted side')):
            material=paint
        elif name.startswith(('Windscreen','Rear glass','Side glass')):
            material=glass
        elif name.startswith(('Chrome','Upper grille | chrome')) or '| bezel' in name:
            material=chrome
        elif name.startswith(('Alloy','Hub')):
            material=alloy
        elif name.startswith('Tyre'):
            material=rubber
        elif name.startswith('Headlamp glass'):
            material=lens
        else:
            continue
        obj.data.materials.clear()
        obj.data.materials.append(material)
    studio=bpy.data.collections.new('Studio')
    scene.collection.children.link(studio)
    bpy.ops.mesh.primitive_plane_add(size=1600,location=(0,0,-.005))
    floor=bpy.context.object
    for collection in list(floor.users_collection):
        collection.objects.unlink(floor)
    studio.objects.link(floor)
    floor.name='Studio floor'
    floor.data.materials.append(studio_material('Studio | warm grey',(.165,.178,.20),0,.62))
    scene.world=bpy.data.worlds.new('Studio environment')
    scene.world.use_nodes=True
    background=scene.world.node_tree.nodes['Background']
    background.inputs['Color'].default_value=(.70,.77,.86,1)
    background.inputs['Strength'].default_value=.42
    for name,position,power,width,length in [
      ('Main softbox',(0,-3.9,5),1180,5.5,3),
      ('Flank softbox',(4,-.5,2.9),950,3.5,6),
      ('Opposing softbox',(-4,-.3,3.8),1000,3.5,6),
      ('Rear rim',(1,4.8,4),1250,4,1.5),
      ('Upper strip',(-.2,.6,6.4),420,2,7),
    ]:
        data=bpy.data.lights.new(name,'AREA')
        data.energy,data.shape,data.size,data.size_y=power,'RECTANGLE',width,length
        obj=bpy.data.objects.new(name,data)
        studio.objects.link(obj)
        obj.location=position
        aim(obj,(0,0,.72))

    def camera(name,position,target,scale=None,lens=52):
        data=bpy.data.cameras.new(name)
        obj=bpy.data.objects.new(name,data)
        studio.objects.link(obj)
        obj.location=position
        aim(obj,target)
        if scale:
            data.type,data.ortho_scale='ORTHO',scale
        else:
            data.lens=lens
        return obj

    views={
      'front':camera('01 | Front',(0,-9,2.18),(0,-.82,.76),3.8),
      'side':camera('02 | Side',(-10,-.04,2.05),(0,-.02,.74),5.85),
      'three-quarter':camera('03 | Front three-quarter',(6.9,-8.2,3.28),(0,-.21,.77),None,65),
    }
    scene.render.engine='CYCLES'
    scene.cycles.device='CPU'
    scene.cycles.samples=20
    scene.cycles.use_denoising=True
    scene.render.resolution_x,scene.render.resolution_y=1080,680
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.film_transparent=False
    scene.view_settings.view_transform='AgX'
    scene.camera=views['three-quarter']
    for a in bpy.context.screen.areas if bpy.context.screen else []:
        if a.type=='VIEW_3D':
            a.spaces.active.region_3d.view_perspective='CAMERA'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'SM5_L43_Exterior.blend'),compress=True)
    for name,obj in views.items():
        scene.camera=obj
        scene.render.filepath=str(ROOT/f'render-{name}.png')
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
