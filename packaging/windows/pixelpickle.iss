; Inno Setup script for the Windows installer. Built by tools/build_windows.ps1:
;   iscc /DAppVersion=<version> /DAppFiles=<dist\PixelPickle> /DOutputDir=<dist> packaging\windows\pixelpickle.iss
; Installs per user by default (no administrator rights needed); the first page offers "for all users" as well.
#ifndef AppVersion
  #error AppVersion is required
#endif
#ifndef AppFiles
  #define AppFiles "..\..\dist\PixelPickle"
#endif
#ifndef OutputDir
  #define OutputDir "..\..\dist"
#endif

[Setup]
AppId={{6F1E2B7C-4A1D-4E5B-9C3A-8D2F0B6E7A51}
AppName=PixelPickle
AppVersion={#AppVersion}
AppVerName=PixelPickle {#AppVersion}
AppPublisher=PixelPickle
AppPublisherURL=https://github.com/rene-timmermans/PixelPickle
AppSupportURL=https://github.com/rene-timmermans/PixelPickle/issues
AppUpdatesURL=https://github.com/rene-timmermans/PixelPickle/releases/latest
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\PixelPickle
DefaultGroupName=PixelPickle
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile=..\..\LICENSE
SetupIconFile=..\..\build\pixelpickle.ico
UninstallDisplayIcon={app}\PixelPickle.exe
UninstallDisplayName=PixelPickle
OutputDir={#OutputDir}
OutputBaseFilename=pixelpickle-{#AppVersion}-windows-x64-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "nl"; MessagesFile: "compiler:Languages\Dutch.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; an update replaces the program folder completely, so no stale files of an older version stay behind
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#AppFiles}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\PixelPickle"; Filename: "{app}\PixelPickle.exe"; AppUserModelID: "PixelPickle.PixelPickle"
Name: "{autodesktop}\PixelPickle"; Filename: "{app}\PixelPickle.exe"; AppUserModelID: "PixelPickle.PixelPickle"; Tasks: desktopicon

[Registry]
; "Open with" in Explorer for the image formats PixelPickle reads; the user's default program is left alone.
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "PixelPickle"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\DefaultIcon"; ValueType: string; ValueData: """{app}\PixelPickle.exe"",0"
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\shell\open\command"; ValueType: string; ValueData: """{app}\PixelPickle.exe"" ""%1"""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".ora"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".png"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".jpg"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".jpeg"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".bmp"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".gif"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".tif"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".tiff"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".webp"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".heic"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".heif"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".avif"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".tga"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".psd"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\Applications\PixelPickle.exe\SupportedTypes"; ValueType: string; ValueName: ".pspimage"; ValueData: ""
Root: HKA; Subkey: "Software\Classes\.ora\OpenWithList\PixelPickle.exe"; ValueType: none; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\.pspimage\OpenWithList\PixelPickle.exe"; ValueType: none; Flags: uninsdeletekey

[Run]
Filename: "{app}\PixelPickle.exe"; Description: "{cm:LaunchProgram,PixelPickle}"; Flags: nowait postinstall skipifsilent
