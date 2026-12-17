"""Authoring and silhouette QA for the two clothed motion lab meshes."""

from pathlib import Path
import sys, math, json, os
import bpy as b
from mathutils import Vector, Quaternion, Matrix

R = Path(__file__).resolve().parents[2]
cache = R / "Saved/Lab/Cache"
maps = R / "SourceArt/Lab/Maps"
pre = R / "Saved/Lab/Previews"


def prep(name):
    b.ops.wm.open_mainfile(filepath=str(cache / (name + ".blend")))
    hero = next(o for o in b.context.scene.objects if o.type == "MESH")
    rig = hero.parent
    kit = os.getenv("KIT", "")
    for mat in hero.data.materials:
        mat.use_nodes = True
        t = mat.node_tree
        shader = t.nodes.get("Principled BSDF")
        kind = mat.name.split("_")[1]

        def sample(label, raw=False):
            if label in ("Base", "N", "Rough"):
                label = kit + label
            x = t.nodes.new("ShaderNodeTexImage")
            x.image = b.data.images.load(str(maps / (name + "_" + label + ".png")))
            if raw:
                x.image.colorspace_settings.name = "Non-Color"
            return x

        color = sample(kind)
        t.links.new(color.outputs[0], shader.inputs["Base Color"])
        shader.inputs["Specular IOR Level"].default_value = 0.21 if kind == "Hair" else 0.42
        shader.inputs["Roughness"].default_value = {"Eyes": 0.18, "Hair": 0.64, "Shoes": 0.58}.get(kind, 0.61)
        if kind == "Shoes" and kit in ("Race", "Swim"):
            shader.inputs["Alpha"].default_value = 0.0
        if kind in ["Hair", "Eyebrows", "Eyelashes", "Eyes", "Base"]:
            alpha = t.nodes.new("ShaderNodeMath")
            alpha.operation = "GREATER_THAN"
            alpha.inputs[1].default_value = 0.31
            t.links.new(color.outputs[1], alpha.inputs[0])
            t.links.new(alpha.outputs[0], shader.inputs["Alpha"])
        if kind == "Base":
            n = sample("N", True)
            normal = t.nodes.new("ShaderNodeNormalMap")
            normal.inputs["Strength"].default_value = 0.7
            t.links.new(n.outputs[0], normal.inputs["Color"])
            t.links.new(normal.outputs[0], shader.inputs["Normal"])
            t.links.new(sample("Rough", True).outputs[0], shader.inputs["Roughness"])
    for m in list(hero.data.shape_keys.key_blocks)[1:]:
        m.value = 0.0
    hero.data.shape_keys.key_blocks["SockFit"].value = float(kit in ("", "Short"))
    hero.data.shape_keys.key_blocks["Summer"].value = float(bool(kit))
    b.context.preferences.filepaths.save_version = 0
    s = b.context.scene
    s.render.engine = "CYCLES"
    s.cycles.samples = int(os.getenv("SAMPLES", "8"))
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 4
    s.cycles.transparent_max_bounces = 18
    try:
        p = b.context.preferences.addons["cycles"].preferences
        p.compute_device_type = "OPTIX"
        p.get_devices()
        for d in p.devices:
            d.use = d.type == "OPTIX"
        if any(d.use for d in p.devices):
            s.cycles.device = "GPU"
    except Exception:
        pass
    s.render.film_transparent = True
    s.render.resolution_x = 1000
    s.render.resolution_y = 1560
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.world = b.data.worlds.new("Studio")
    s.world.color = (0.42, 0.49, 0.59)

    def aim(o, target):
        o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()

    for pos, pwr, size, c in [
        ((-180, -189, 287), 890000, 185, (1, 0.94, 0.87)),
        ((174, -140, 205), 340000, 170, (0.75, 0.87, 1)),
        ((80, 124, 224), 920000, 80, (0.77, 0.91, 1)),
    ]:
        b.ops.object.light_add(type="AREA", location=pos)
        o = b.context.object
        o.data.energy = pwr
        o.data.size = size
        o.data.color = c
        aim(o, (0, 0, 117))
    b.ops.object.camera_add(location=(130, -465, 118))
    cam = b.context.object
    s.camera = cam
    cam.data.lens = 83
    aim(cam, (0, -3, 89))
    s.view_settings.look = "AgX - Medium High Contrast"
    return hero, rig, cam, aim, s


def pose(name, rig, mode, t):
    if mode == "rest":
        return
    d = json.loads((cache / (name + "_pose.json")).read_text())
    pose = d[mode]["frames"][int(t) % len(d[mode]["frames"])]
    bs = d["order"]
    glob = {}
    for key, quat in zip(bs, pose[3:]):
        q = Quaternion((quat[3], quat[0], quat[1], quat[2]))
        p = rig.pose.bones[key]
        parent = p.parent
        p.rotation_mode = "QUATERNION"
        p.rotation_quaternion = (glob[parent.name].inverted() @ q) if parent else q
        glob[key] = q
    rig.pose.bones["pelvis"].location = Vector(pose[:3])
    b.context.view_layer.update()


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1 :]
    for name in argv or ["Mira", "Theo"]:
        ob, rig, cam, aim, s = prep(name)
        for variant in os.getenv("POSES", "rest").split(","):
            mode, _, i = variant.partition(":")
            pose(name, rig, mode, i or 0)
            if mode == "rest":
                cam.data.lens = 72
            elif mode == "jump":
                cam.data.lens = 70
                aim(cam, (0, -3, 112))
            else:
                cam.data.lens = 83
                aim(cam, (0, -3, 89))
            if os.getenv("PORTRAIT"):
                cam.location = (32, -151, 161 if name == "Mira" else 175)
                aim(cam, (0, -7, 154 if name == "Mira" else 168))
                cam.data.lens = 96
                s.render.resolution_x = 880
                s.render.resolution_y = 940
            if os.getenv("BACK"):
                cam.location = (178, 454, 119)
                aim(cam, (0, 0, 89))
            if os.getenv("SIDE"):
                cam.location = (465, -130, 119)
                aim(cam, (0, 0, 89))
            for k, v in json.loads(os.getenv("SHAPES", "{}")).items():
                ob.data.shape_keys.key_blocks[k].value = v
            s.render.filepath = str(
                pre
                / (
                    name
                    + "_"
                    + os.getenv("KIT", "")
                    + variant.replace(":", "")
                    + os.getenv("TAG", "")
                    + ".png"
                )
            )
            b.ops.render.render(write_still=True)
