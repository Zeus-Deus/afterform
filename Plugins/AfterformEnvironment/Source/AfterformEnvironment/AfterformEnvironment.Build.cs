using UnrealBuildTool;
public class AfterformEnvironment : ModuleRules
{
    public AfterformEnvironment(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "AfterformCore" });
    }
}
