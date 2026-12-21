"""Prepare artist-editable files with relative image links, wardrobe switches, and a lit inspection camera.
Run in a fresh Blender. This does not touch the exported runtime FBX or Unreal content.
"""

import bpy as b
from pathlib import Path
from mathutils import Vector

R = Path(__file__).resolve().parents[2]
C = R / "Saved/Lab/Cache"
dest = R / "SourceArt/Lab"


def direction(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()


def author(name):
    b.ops.wm.open_mainfile(filepath=str(C / (name + "_finished.blend")))
    hero = next(o for o in b.context.scene.objects if o.type == "MESH")
    rig = hero.parent
    rig.name = "Afterform | " + name
    rig["Outfit"] = 0
    rig.id_properties_ui("Outfit").update(
        min=0, max=4 if name == "Mira" else 3, soft_min=0, soft_max=4 if name == "Mira" else 3,
        description="0 Training / 1 Shorts / 2 Racing / 3 Athletic swim" + (" / 4 Blue-white striped string halter" if name == "Mira" else "")
    )

    def drive(prop, attr, expr):
        curve = prop.driver_add(attr)
        d = curve.driver
        d.type = "SCRIPTED"
        v = d.variables.new()
        v.name = "kit"
        v.type = "SINGLE_PROP"
        v.targets[0].id = rig
        v.targets[0].data_path = '["Outfit"]'
        d.expression = expr

    keys = hero.data.shape_keys.key_blocks
    keys["LidArc"].value = 0.94
    drive(keys["Summer"], "value", "kit > 0")
    drive(keys["SockFit"], "value", "kit < 2")
    for i, m in enumerate(hero.data.materials):
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()

        def make(kind, x, y):
            ob = nt.nodes.new(kind)
            ob.location = (x, y)
            return ob

        wire = nt.links.new

        def tex(k, x, y, non=False):
            t = make("ShaderNodeTexImage", x, y)
            t.image = b.data.images.load(str(dest / "Maps" / (name + "_" + k + ".png")))
            t.label = k
            t.image.filepath = "//Maps/" + name + "_" + k + ".png"
            if non:
                t.image.colorspace_settings.name = "Non-Color"
            return t

        shader = make("ShaderNodeBsdfPrincipled", 400, 120)
        out = make("ShaderNodeOutputMaterial", 770, 120)
        wire(shader.outputs[0], out.inputs[0])
        shader.inputs["Roughness"].default_value = (0.51, 0.24, 0.68, 0.69, 0.64, 0.59)[i]
        shader.inputs["Specular IOR Level"].default_value = 0.18 if i in (2, 3, 4) else 0.33
        if i == 0:
            # Switch colour, normal, roughness and coverage in lockstep. Each kit is complete by itself.
            sets = [["", "Training"], ["Short", "Shorts"], ["Race", "Racing"], ["Swim", "Swimming"]]
            if name == "Mira":
                sets.append(["Halter", "Blue-white striped string halter"])
            for k, slot in enumerate(("Base", "N", "Rough", "Foot mask")):
                current = None
                y = 1100 - 530 * k
                for j, (tag, label) in enumerate(sets):
                    if k == 3:
                        t = nt.nodes["Base_" + str(j)]
                        value = t.outputs["Alpha"]
                    else:
                        t = tex(tag + slot, -2282 + j * 432, y, k != 0)
                        t.name = slot + "_" + str(j)
                        t.label = label + " / " + slot
                        value = t.outputs[0]
                    if j == 0:
                        current = value
                        continue
                    m0 = make("ShaderNodeMixRGB", -1745 + (j - 1) * 435, y - 255)
                    m0.name = "Style_" + str(j) + "_" + slot
                    m0.label = label
                    drive(m0.inputs[0], "default_value", f"kit == {j}")
                    wire(current, m0.inputs[1])
                    wire(value, m0.inputs[2])
                    current = m0.outputs[0]
                if k == 1:
                    normal = make("ShaderNodeNormalMap", 40, 490)
                    normal.inputs[0].default_value = 0.78
                    wire(current, normal.inputs["Color"])
                    current = normal.outputs[0]
                wire(current, shader.inputs[("Base Color", "Normal", "Roughness", "Alpha")[k]])
        else:
            label = ["", "Eyes", "Eyebrows", "Eyelashes", "Hair", "Shoes"][i]
            t = tex(label, -535, 210)
            wire(t.outputs[0], shader.inputs["Base Color"])
            if i == 5:
                shader.name = "Footwear"
                drive(shader.inputs["Alpha"], "default_value", "kit < 2")
            else:
                op = make("ShaderNodeMath", -88, -161)
                op.operation = "GREATER_THAN"
                op.inputs[1].default_value = 0.31 if i == 4 else 0.28
                wire(t.outputs[1], op.inputs[0])
                wire(op.outputs[0], shader.inputs["Alpha"])
            if i == 4:
                hair = tex("HairN", -535, -306, True)
                normal = make("ShaderNodeNormalMap", 72, -346)
                wire(hair.outputs[0], normal.inputs["Color"])
                wire(normal.outputs[0], shader.inputs["Normal"])
    scene = b.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.cycles.transparent_max_bounces = 18
    scene.render.resolution_x = 960
    scene.render.resolution_y = 1180
    scene.render.resolution_percentage = 100
    camera_pos = (180, -463, 121)
    target = (0, -6, 91 if name == "Theo" else 84)
    b.ops.object.camera_add(location=camera_pos)
    cam = b.context.object
    cam.name = "Study | Camera"
    cam.data.clip_start = 0.1
    cam.data.clip_end = 3500
    cam.data.lens = 81.0
    direction(cam, target)
    scene.camera = cam
    b.ops.mesh.primitive_plane_add(size=2800, location=(0, 0, -0.04))
    plane = b.context.object
    plane.name = "Study | Ground"
    floor = b.data.materials.new("Studio slate")
    floor.diffuse_color = (0.039, 0.061, 0.079, 1)
    floor.roughness = 0.76
    plane.data.materials.append(floor)
    for i, (loc, energy, radius, col) in enumerate(
        [
            ((-229, -328, 362), 2200000, 294, (1.0, 0.874, 0.749)),
            ((217, -200, 241), 1120000, 274, (0.79, 0.918, 1.0)),
            ((21, 179, 346), 1680000, 232, (1.0, 0.964, 0.92)),
        ]
    ):
        b.ops.object.light_add(type="AREA", location=loc)
        l = b.context.object
        l.name = ["Key", "Fill", "Edge"][i]
        l.data.energy = energy
        l.data.size = radius
        l.data.color = col
        direction(l, target)
    scene.world = b.data.worlds.new("Soft slate")
    scene.world.color = (0.236, 0.26, 0.31)
    b.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    b.context.view_layer.objects.active = rig
    rig.show_in_front = False
    for screen in b.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                sp = area.spaces.active
                sp.region_3d.view_distance = 302
                sp.region_3d.view_location = target
                sp.region_3d.view_rotation = cam.rotation_euler.to_quaternion()
                sp.clip_start = 0.1
                sp.clip_end = 3800
                sp.overlay.show_overlays = False
                sp.shading.color_type = "TEXTURE"
    for txt in list(b.data.texts):
        b.data.texts.remove(txt)
    intro = b.data.texts.new("About the athlete")
    intro.write(
        "Select the armature. In Object Properties > Custom Properties choose Outfit: 0 Training, 1 Shorts, 2 Racing, 3 Athletic swim. "
        + ("4 Blue-white striped string halter. " if name == "Mira" else "")
        + "Use Material Preview or F12. The complete shape key set is on SK_"
        + name
        + ". The real-time solver is in Unreal and does not run in this working file."
    )
    b.context.preferences.filepaths.save_version = 0
    scene.render.filepath = "//Previews/" + name + "-"
    b.context.scene.frame_set(1)
    b.ops.wm.save_as_mainfile(
        filepath=str(dest / ("SK_" + name + ".blend")), relative_remap=False, compress=True
    )
    print("AF portable art", name)


import sys
for n in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) or ("Mira", "Theo"):
    assert n in ("Mira", "Theo")
    author(n)
