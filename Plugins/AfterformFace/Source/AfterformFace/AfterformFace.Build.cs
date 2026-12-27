using UnrealBuildTool;
public class AfterformFace : ModuleRules
{
    public AfterformFace(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "AfterformCore" });
    }
}
