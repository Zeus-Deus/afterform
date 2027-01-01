using UnrealBuildTool;
public class AfterformCloth : ModuleRules
{
    public AfterformCloth(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "AfterformCore", "ProceduralMeshComponent" });
        // Reading the wearer's triangles for contact
        PrivateDependencyModuleNames.AddRange(new[] { "RenderCore", "RHI" });
    }
}
