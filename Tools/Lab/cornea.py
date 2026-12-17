"""Eye-tangent correction at the interface between air and the clear cap.

The mesh already contains a concave iris bed, so correct the difference between
straight and transmitted ray slopes, rather than adding a second recession.
The clear cutout, animation and existing pupil control are deliberately separate.
"""

import unreal as u

E = u.MaterialEditingLibrary
P = u.MaterialProperty

ATLAS = r"""
float2 q = Atlas * 1024.;
float2 ca = q-float2(300.5,719.5);
float2 cb = q-float2(724.5,303.5);
float signX = dot(ca,ca)<dot(cb,cb) ? 1. : -1.;
float2 uvOffset = signX>0. ? ca : cb;
float radius = length(uvOffset);
// These are the fitted head's two separate UV islands. Increasing V is down;
// the two chart rolls have opposite sign. X crosses the head towards its left.
float3 up = normalize(HeadUpWS + float3(0,0,.0001));
float3 lateral = normalize(cross(EyeAxisWS,up)+float3(.0001,0.,0.));
float3 axis = normalize(EyeAxisWS-.018*signX*lateral);
float3 right = normalize(cross(axis,up)+float3(.0001,0.,0.));
float3 top = normalize(cross(right,axis)+float3(0.,0.,.0001));
float3 uAxis = .99144*right - .13053*signX*top;
float3 vAxis = -.13053*signX*right - .99144*top;
"""

RAY = (
    r"""
if(dot(EyeAxisWS,EyeAxisWS)<.5) return Atlas;
"""
    + ATLAS
    + r"""
// The sampled iris is about 0.0057 cm per texel at the pole. Bound the offset
// well inside its limbus, and fade to the real mesh at grazing angles.
float3 V = normalize(ViewWS);
float3 v = float3(dot(uAxis,V),dot(vAxis,V),dot(axis,V));
float2 xy = uvOffset*.0057;
float3 cap = normalize(float3(xy,sqrt(max(.05,.81*.81-dot(xy,xy)))));
float3 inside = refract(-v,cap,1./1.376);
float2 drift = inside.xy/max(.32,-inside.z)+v.xy/max(.32,v.z);
float depth = .165*(1.-smoothstep(39.,113.,radius));
float2 shift = drift*depth/.0057;
shift *= min(1.,8.5/max(.001,length(shift)));
float window = smoothstep(.3,.72,v.z)*smoothstep(.10,.52,dot(v,cap));
return Atlas+window*shift/1024.;
"""
)

TINT = (
    r"""
if(dot(EyeAxisWS,EyeAxisWS)<.5) return Pigment;
"""
    + ATLAS
    + r"""
// A partial lid shadow falls on the iris bed and white, not on the
// reflecting cap. It follows the opening, not the painted pupil.
float3 delta = PosWS-(signX>0. ? GlobeL : GlobeR);
float y = dot(delta,up)+.65*(dot(axis,up)-.026);
float x = abs(dot(delta,lateral));
float cover = smoothstep(.018,.445,y+.142*x*x+.48*LidClosure);
float lower = 1.-smoothstep(-.485,-.265,y-.122*x*x-.21*LidClosure);
float contact = (1.-.33*cover)*(1.-.113*lower);
float3 light = normalize(SunWS+float3(0.,0.,.0001));
float2 lamp = float2(dot(light,uAxis),dot(light,vAxis));
float gate = min(1.,length(SunWS))*saturate(dot(axis,light)*1.25+.12);
float iris = smoothstep(25.,45.,radius)*(1.-smoothstep(89.,110.,radius));
// Light entering from above reaches the lower stroma, beneath the
// corneal reflection. Preserve the pupils, and avoid a synthetic glow.
float relief = .08 - .395*dot(lamp,uvOffset/max(26.,radius));
float sclera = smoothstep(99.,125.,radius);
float3 warm = lerp(float3(1.,1.,1.),float3(1.055,1.008,.985),sclera);
float3 dyed = Pigment * (1.+iris*gate*relief) * warm;
return saturate(dyed*contact);
"""
)


def named(m, expression):
    slots = [str(x.get_editor_property("input_name")) for x in expression.get_editor_property("inputs")]
    actual = list(E.get_inputs_for_material_expression(m, expression))
    assert len(slots) == len(actual) and all(actual)
    return dict(zip(slots, actual))


def base_sample(m):
    current = E.get_material_property_input_node(m, P.MP_BASE_COLOR)
    if isinstance(current, u.MaterialExpressionCustom):
        assert current.get_editor_property("description") == "Iris bed and lid contact"
        return named(m, current)["Pigment"]
    return current


def apply(m):
    source = base_sample(m)
    shell = E.get_material_property_input_node(m, P.MP_OPACITY_MASK)
    reflection = E.get_material_property_input_node(m, P.MP_EMISSIVE_COLOR)
    mirrors = named(m, reflection)
    assert source != shell and source.get_editor_property("texture") == shell.get_editor_property("texture")
    (aperture,) = [n for n in E.get_inputs_for_material_expression(m, source) if n]
    assert aperture.get_editor_property("description") == "Iris aperture"
    ray = named(m, aperture)["EyeUV"]
    color = E.get_material_property_input_node(m, P.MP_BASE_COLOR)
    if color == source:
        coord = ray
        assert isinstance(coord, u.MaterialExpressionTextureCoordinate)
        axis = E.create_material_expression(m, u.MaterialExpressionVectorParameter, -2510, -1204)
        axis.set_editor_property("parameter_name", "EyeAxisWS")
        axis.set_editor_property("default_value", u.LinearColor(0, 0, 0, 0))

        def make(desc, x, y, kind, wiring):
            ob = E.create_material_expression(m, u.MaterialExpressionCustom, x, y)
            ob.set_editor_property("description", desc)
            ob.set_editor_property("output_type", kind)
            pins = []
            for k in wiring:
                slot = u.CustomInput()
                slot.set_editor_property("input_name", k)
                pins.append(slot)
            ob.set_editor_property("inputs", pins)
            for k, val in wiring.items():
                assert E.connect_material_expressions(val, "RGB" if k == "Pigment" else "", ob, k), k
            return ob

        common = dict(Atlas=coord, EyeAxisWS=axis, HeadUpWS=mirrors["HeadUpWS"])
        ray = make(
            "Refracted iris coordinates",
            -1300,
            -1270,
            u.CustomMaterialOutputType.CMOT_FLOAT2,
            dict(**common, ViewWS=mirrors["ViewWS"]),
        )
        assert E.connect_material_expressions(ray, "", aperture, "EyeUV")
        wiring = dict(**common, Pigment=source)
        for k in ("PosWS", "GlobeL", "GlobeR", "SunWS", "LidClosure"):
            wiring[k] = mirrors[k]
        color = make("Iris bed and lid contact", -223, -1258, u.CustomMaterialOutputType.CMOT_FLOAT3, wiring)
        assert E.connect_material_property(color, "", P.MP_BASE_COLOR)
    assert ray.get_editor_property("description") == "Refracted iris coordinates"
    assert color.get_editor_property("description") == "Iris bed and lid contact"
    ray.set_editor_property("code", RAY)
    color.set_editor_property("code", TINT)
    assert named(m, color)["Pigment"] == source and named(m, ray)["EyeAxisWS"] == named(m, color)["EyeAxisWS"]
    assert not any(E.get_inputs_for_material_expression(m, shell))
