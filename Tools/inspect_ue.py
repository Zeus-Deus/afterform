import unreal as u

for t in [
    u.SkeletalMesh,
    u.SkeletalMeshComponent,
    u.SkeletalMeshEditorSubsystem,
    u.LevelEditorSubsystem,
    u.EditorLevelLibrary,
    u.FbxSkeletalMeshImportData,
    u.CameraComponent,
]:
    print(
        "AFPROBE",
        t,
        [
            x
            for x in dir(t)
            if any(w in x for w in ["morph", "camera", "mesh", "vertex", "level", "activate", "focus"])
        ],
    )
print("AFPROBE", u.Paths.project_dir())
