"""The fabric used by free-hanging garments: solid cloth with a lining, or a see-through grid."""

from pathlib import Path
import sys

import unreal as u

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shaders import Graph

g = Graph("Drape", two_sided=True, blend_mode=u.BlendMode.BLEND_MASKED)
uv = g.obj("TextureCoordinate")
side = g.obj("TwoSidedSign")
grid = g.par("Grid")
# Grid runs from 0 to 1 and wipes the cloth from the attachment down to the hem.
# The grid has the same square cells at any distance, and widens before it can alias.
lines = """
float2 cell=Coord*float2(16.,40.);
float2 away=abs(frac(cell)-.5);
float2 width=max(fwidth(cell)*.9,.055);
float2 near=smoothstep(.5-width,.5,away);
float show=saturate((Grid*1.35-Coord.y)*14.);
"""
g.out(
    "BASE_COLOR",
    g.custom(
        "Cloth, lining and grid",
        lines
        + """
float2 yarn=Coord*float2(900.,620.);
float twill=sin(6.283185*(yarn.x+yarn.y))*saturate(1.-length(fwidth(yarn))*.6);
float3 cloth=lerp(Lining,Colour,step(0.,Side))*(1.+.05*twill);
return lerp(cloth,Colour*2.2+.05,show*max(near.x,near.y));
""",
        3,
        -220,
        Coord=uv,
        Side=side,
        Colour=g.vec("Colour", (0.36, 0.012, 0.022, 1)),
        Lining=g.vec("Lining", (0.55, 0.30, 0.07, 1)),
        Grid=grid,
    ),
)
g.out("OPACITY_MASK", g.custom("Grid lines", lines + "return lerp(1.,max(near.x,near.y),show);", 1, 60, Coord=uv, Grid=grid))
g.out("ROUGHNESS", g.par("Roughness", 0.62))
g.out("SPECULAR", 0.3)
# The mesh is rebuilt every frame. The component stores how far each vertex moved in UV1 and UV2, so
# temporal smoothing and motion blur know where the cloth came from.
xy = g.obj("TextureCoordinate", coordinate_index=1)
z = g.obj("TextureCoordinate", coordinate_index=2)
back = g.custom("Where it was", "return -float3(A,B.x);", 3, 420, A=xy, B=z)
switch = g.obj("PreviousFrameSwitch", -200, 420)
still = g.obj("Constant3Vector", -440, 560, constant=u.LinearColor(0, 0, 0, 1))
names = [str(n) for n in u.MaterialEditingLibrary.get_material_expression_input_names(switch)]
print("AF Shore switch inputs", names)
g.connect(still, switch, names[0])
g.connect(back, switch, names[1])
g.out("WORLD_POSITION_OFFSET", switch)
g.save()
