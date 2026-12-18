// The editor module that makes ClappeReal a code plugin. The menu itself is Python (Content/Python).
using UnrealBuildTool;

public class ClappeRealEditor : ModuleRules
{
	public ClappeRealEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Projects" });
	}
}
