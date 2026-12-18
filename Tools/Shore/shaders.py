"""Helpers for creating only Shore-owned graphs in UE's unattended Python commandlet."""

from pathlib import Path
import unreal as u

R = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
E = u.MaterialEditingLibrary
P = u.MaterialProperty
A = u.EditorAssetLibrary
T = u.AssetToolsHelpers.get_asset_tools()
D = "/Game/Hall/Shore"


def put(obj, **attrs):
    for k, v in attrs.items():
        obj.set_editor_property(k, v)
    return obj


def load(name):
    m = u.load_asset(name if name.startswith("/") else D + "/" + name)
    assert m, name
    return m


def image(name):
    src = R / "SourceArt/Shore" / (name + ".png")
    task = put(
        u.AssetImportTask(),
        filename=str(src),
        destination_path=D,
        automated=True,
        save=True,
        replace_existing=True,
        replace_existing_settings=True,
    )
    T.import_asset_tasks([task])
    return load(name)


class Graph:
    def __init__(self, name, **attrs):
        n = "M_" + name
        if A.does_asset_exist(D + "/" + n):
            mat = load(n)
            E.delete_all_material_expressions(mat)
        else:
            mat = T.create_asset(n, D, u.Material, u.MaterialFactoryNew())
        self.mat = put(mat, **attrs)
        self.index = 0

    def obj(self, kind, x=-1200, y=None, **params):
        cls = getattr(u, "MaterialExpression" + kind)
        if y is None:
            y = self.index * 205 - 600
            self.index += 1
        return put(E.create_material_expression(self.mat, cls, x, y), **params)

    def par(self, name, v=0.0):
        return self.obj("ScalarParameter", parameter_name=name, default_value=float(v))

    def vec(self, name, rgba):
        return self.obj("VectorParameter", parameter_name=name, default_value=u.LinearColor(*rgba))

    def tex(self, path, normal=False):
        return self.obj(
            "TextureSample",
            texture=load(path),
            sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL
            if normal
            else u.MaterialSamplerType.SAMPLERTYPE_COLOR,
        )

    def custom(self, name, code, count=3, y=0, **params):
        node = self.obj(
            "Custom",
            -440,
            y,
            description=name,
            code=code,
            output_type=getattr(u.CustomMaterialOutputType, "CMOT_FLOAT" + str(count)),
            inputs=[put(u.CustomInput(), input_name=k) for k in params],
        )
        for k, arg in params.items():
            self.connect(arg, node, k)
        return node

    def connect(self, source, dest, key):
        a, output = source if isinstance(source, tuple) else (source, "")
        assert E.connect_material_expressions(a, output, dest, key), (self.mat.get_name(), key, output)

    def out(self, field, v, slot=""):
        if type(v) in (float, int):
            v = self.obj("Constant", -420, self.index * 166 + 260, r=float(v))
            self.index += 1
        if isinstance(v, (list, tuple)):
            v = self.obj("Constant3Vector", -420, -490, constant=u.LinearColor(*v, 1))
        assert E.connect_material_property(v, slot, getattr(P, "MP_" + field)), field

    def save(self):
        assert A.save_loaded_asset(self.mat, False)
        print("AF Shore " + self.mat.get_name())
