// Copyright (c) 2026 alkank. MIT License.
#include "ClappeRealEditorModule.h"

#include "Misc/CoreDelegates.h"
#include "Modules/ModuleManager.h"

DEFINE_LOG_CATEGORY(LogClappeReal);

void FClappeRealEditorModule::StartupModule()
{
	// Every plugin module is loaded once the engine has started, so check then.
	PostEngineInitHandle = FCoreDelegates::GetOnPostEngineInit().AddRaw(this, &FClappeRealEditorModule::CheckPython);
}

void FClappeRealEditorModule::ShutdownModule()
{
	FCoreDelegates::GetOnPostEngineInit().Remove(PostEngineInitHandle);
}

void FClappeRealEditorModule::CheckPython()
{
	if (!FModuleManager::Get().IsModuleLoaded(TEXT("PythonScriptPlugin")))
	{
		UE_LOG(LogClappeReal, Error,
			TEXT("ClappeReal needs the Python Editor Script Plugin: enable it in Edit > Plugins and restart."));
	}
}

IMPLEMENT_MODULE(FClappeRealEditorModule, ClappeRealEditor)
