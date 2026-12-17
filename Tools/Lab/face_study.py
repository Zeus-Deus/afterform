"""Orthographic, front-on facial reference images; used for restoring details to the game UVs."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
from lookdev import prep, pre, b

for name in ["Mira", "Theo"]:
    ob, rig, cam, aim, s = prep(name)
    z = 158.3 if name == "Mira" else 171.4
    cam.location = (0, -138, z)
    aim(cam, (0, -8, z))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 31.3 if name == "Mira" else 33.6
    s.render.resolution_x = s.render.resolution_y = 1152
    s.render.film_transparent = False
    s.world.color = (0.64, 0.64, 0.64)
    s.cycles.samples = 18
    for light in list(s.objects):
        if light.type == "LIGHT":
            b.data.objects.remove(light, do_unlink=True)
    for pos, power, r in [
        ((-124, -218, z + 71), 336000, 265),
        ((124, -218, z + 71), 336000, 265),
        ((0, -162, z - 90), 121000, 150),
    ]:
        b.ops.object.light_add(type="AREA", location=pos)
        o = b.context.object
        o.data.energy = power
        o.data.size = r
        aim(o, (0, -8, z))
    s.render.filepath = str(pre / (name + "_registration.png"))
    b.ops.render.render(write_still=True)
