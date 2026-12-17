"""A cooked, responsive cloth fold is a shading detail, not another displacement driver.
Install the normal graph on existing materials without replacing any subgraphs or sampler state.
"""

import unreal as u
from skin import E, P, NORMAL

# Seam-free tangential normal variation. Form a softly irregular fan of tension
# ridges around the pinch. Radius and slope follow the *solved* local offset.
# FoldAmount is zero for neutral poses and reference tests. No extra light term,
# baked shadows, or changes to the alpha/coverage of a kit.
KNIT = r"""
float3 Knot = DeltaCM - axis*dot(DeltaCM,axis);
float2 clothPoint = Knot.xy;
float KnitTension = saturate(1.0-8.0*Mask.g) * saturate(FoldAmount) * guard;
float clothSq = dot(clothPoint,clothPoint);
if (KnitTension > .0001 && clothSq < 225.0) {
    float clothR = sqrt(max(.01,clothSq));
    float2 along = clothPoint / clothR;
    float2 crosswise = float2(-along.y,along.x);
    float theta = atan2(along.y,along.x+.00001);
    float loadN = dot(PushCM,axis);
    float2 slide = PushCM.xy - axis.xy*loadN;
    float loft = saturate(.34*abs(loadN) + .25*length(slide));
    float grab = smoothstep(-.15,1.05,loadN+.54*length(slide));
    float envelope = (1.0-smoothstep(4.6,min(14.9,r),clothR)) * smoothstep(.44,2.4,clothR);
    float bend = 7.*theta+.47*sin(3.*theta+.85)+.32*sin(2.*theta+.58*clothR)+.065*clothR;
    float f1=sin(bend); float f2=sin(11.*theta-.16*clothR+.67*sin(bend));
    float grain = .47+.53*smoothstep(-.63,.98,sin(3.*theta-1.6)+dot(slide,along)*.19);
    float2 folds=crosswise*(.408*f1+.159*f2+.083*sin(bend*2.+.72))*grain;
    float2 buckle=along*sin(2.85*clothR+.72*sin(bend))*.075;
    result.xy += (folds*(.33+.67*grab)+buckle)*loft*envelope*KnitTension;
}
"""


def apply(mat):
    surface = E.get_material_property_input_node(mat, P.MP_NORMAL)
    assert surface.get_editor_property("description") == "Surface differential"
    pins = list(surface.get_editor_property("inputs"))
    if not any(str(n.get_editor_property("input_name")) == "FoldAmount" for n in pins):
        param = E.create_material_expression(mat, u.MaterialExpressionScalarParameter, -881, 900)
        param.set_editor_property("parameter_name", "FoldAmount")
        param.set_editor_property("default_value", 0.0)
        pin = u.CustomInput()
        pin.set_editor_property("input_name", "FoldAmount")
        pins.append(pin)
        surface.set_editor_property("inputs", pins)
        assert E.connect_material_expressions(param, "", surface, "FoldAmount")
    marker = "return normalize(float3(result.xy,max(.22,result.z)));"
    assert NORMAL.count(marker) == 1
    surface.set_editor_property("code", NORMAL.replace(marker, KNIT + marker))
    inputs = E.get_inputs_for_material_expression(mat, surface)
    # A previous moisture upgrade appends 3 pins. Rebuild the base differential
    # first, then let water_finish.apply refresh the existing wet layer once.
    assert all(inputs) and len(inputs) in (9, 12)
    if len(inputs) == 12:
        assert inputs[9].get_editor_property("parameter_name") == "WetFinish"
