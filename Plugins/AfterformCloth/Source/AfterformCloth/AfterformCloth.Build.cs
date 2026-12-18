using UnrealBuildTool;
public class AfterformCloth : ModuleRules
{
    public AfterformCloth(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "AfterformCore", "ProceduralMeshComponent" });
    }
}
