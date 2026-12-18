The C++ editor module that the Fab build adds to the plugin (Fab requires a code module).
Kept out of unreal/ClappeReal/Plugins/ClappeReal so a clone opens without a C++ compiler.
scripts/build-fab-plugin.ps1 copies Source/ into the packaged plugin and adds modules.json to its .uplugin.
