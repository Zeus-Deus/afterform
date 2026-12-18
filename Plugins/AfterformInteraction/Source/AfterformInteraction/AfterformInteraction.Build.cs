using UnrealBuildTool;
public class AfterformInteraction : ModuleRules
{
    public AfterformInteraction(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "AfterformCore" });
    }
}
