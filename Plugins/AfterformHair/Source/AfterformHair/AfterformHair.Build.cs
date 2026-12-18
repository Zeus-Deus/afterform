using UnrealBuildTool;
public class AfterformHair : ModuleRules
{
    public AfterformHair(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "AfterformCore" });
    }
}
