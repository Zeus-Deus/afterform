using UnrealBuildTool;

public class MillRace : ModuleRules
{
    public MillRace(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] {
            "Core", "CoreUObject", "Engine", "AfterformCore", "AfterformEnvironment"
        });
    }
}
