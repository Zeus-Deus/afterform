import unreal as u

for n in (
    "SubsurfaceProfileFactory",
    "SubsurfaceProfile",
    "SubsurfaceProfileStruct",
    "MaterialExpressionCustom",
    "CustomInput",
    "SubsurfaceProfileFactoryNew",
    "MaterialExpressionTextureCoordinate",
    "MaterialExpressionBlendAngleCorrectedNormals",
    "MaterialExpressionTransform",
    "CustomMaterialOutputType",
):
    print("AF CLASS " + n + " " + str(getattr(u, n, None)))
print("AF SCATTER " + str([k for k in dir(u.MaterialShadingModel) if "SUB" in k]))
print("AF CUSTOM " + str([k for k in dir(u.CustomMaterialOutputType) if "FLOAT" in k]))
print(
    "AF MATERIAL "
    + str(
        [k for k in dir(u.MaterialProperty) if any(w in k for w in ["OPACITY", "AMBIENT", "COLOR", "NORMAL"])]
    )
)
print("AF TRANSFORM " + str([k for k in dir(u.MaterialVectorCoordTransform) if "TRANSFORM" in k]))
