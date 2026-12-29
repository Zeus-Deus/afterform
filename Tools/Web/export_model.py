"""Export only the dressed demo mesh from a scratch copy prepared with Tools/Face/add_shapes.py.

Blender: -b --factory-startup --disable-autoexec Mira.blend -P Tools/Web/export_model.py -- Mira.glb
The exporter does not save the opened scene. Texture encoding is a separate step, from checked-in maps only.
"""

import sys
from pathlib import Path

import bpy


# A bounded set of targets for this character. The SDK itself supports all 52 face channels.
keys = set('''jawOpen mouthClose mouthFunnel mouthPucker mouthLowerDownLeft mouthLowerDownRight
              mouthSmileLeft mouthSmileRight mouthUpperUpLeft mouthUpperUpRight mouthPressLeft mouthPressRight
              mouthStretchLeft mouthStretchRight eyeBlinkLeft eyeBlinkRight eyeLookUpLeft eyeLookUpRight
              eyeLookDownLeft eyeLookDownRight eyeLookInLeft eyeLookInRight eyeLookOutLeft eyeLookOutRight
              browInnerUp browDownLeft browDownRight cheekSquintLeft cheekSquintRight
              TailX TailZ TissueBellyZ TissueArmLZ TissueArmRZ Breath SockFit'''.split())
keys.update('Tissue' + r + side + axis for r in ('Hip', 'Leg') for side in 'LR' for axis in 'XYZ')
output = Path(sys.argv[sys.argv.index('--') + 1]).absolute()
if output.suffix != '.glb' or output.exists() or output.is_symlink() or output.resolve() != output:
    raise SystemExit('Choose a new, ordinary .glb path')
body = bpy.data.objects['SK_Mira']
rig = body.parent
if rig.type != 'ARMATURE' or not keys <= set(body.data.shape_keys.key_blocks.keys()):
    raise SystemExit('Expected the prepared athlete with speech shapes')
for ob in (rig, body):
    ob.animation_data_clear()
    ob.hide_set(False)
    ob.hide_render = False
rig.data.pose_position = 'REST'
body.data.shape_keys.animation_data_clear()
for key in list(body.data.shape_keys.key_blocks)[1:]:
    key.value = 0
    if key.name not in keys:
        body.shape_key_remove(key)
# A small set of non-textured named slots. No original file names, drivers, scene lights or studio metadata.
for slot in body.material_slots:
    old = slot.material
    label = old.name
    old.name = 'Unused'
    slot.material = bpy.data.materials.new(label)
    slot.material.diffuse_color = old.diffuse_color
bpy.context.scene.unit_settings.scale_length = 1
rig.scale = (.01, .01, .01)
bpy.ops.object.select_all(action='DESELECT')
body.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.context.view_layer.update()
if bpy.ops.export_scene.gltf(filepath=str(output), use_selection=True, export_animations=False,
                             export_extras=False, export_skins=True, export_yup=True, export_morph=True,
                             export_morph_normal=False, export_try_sparse_sk=True, export_try_omit_sparse_sk=True,
                             export_vertex_color='NONE', export_materials='EXPORT', export_tangents=False) != {'FINISHED'}:
    raise RuntimeError('Character export failed')
