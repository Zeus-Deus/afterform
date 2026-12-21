using UnrealBuildTool;

public class DockGear : ModuleRules
{
    public DockGear(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "AfterformCore", "AfterformExtensions"
        });
    }
}
