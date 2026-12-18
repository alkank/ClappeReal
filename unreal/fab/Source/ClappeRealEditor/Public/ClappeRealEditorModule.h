// Copyright (c) 2026 alkank. MIT License.
#pragma once

#include "CoreMinimal.h"
#include "Modules/ModuleInterface.h"

DECLARE_LOG_CATEGORY_EXTERN(LogClappeReal, Log, All);

/** Checks at startup that the Python Editor Script Plugin, which runs the ClappeReal menu, is loaded. */
class FClappeRealEditorModule : public IModuleInterface
{
public:
	virtual void StartupModule() override;
	virtual void ShutdownModule() override;

private:
	void CheckPython();
	FDelegateHandle PostEngineInitHandle;
};
