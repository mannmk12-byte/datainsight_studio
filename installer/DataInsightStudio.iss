; ============================================================
;  DataInsight Studio — Windows installer (Inno Setup)
;  Compile with Inno Setup (https://jrsoftware.org/isinfo.php):
;     - Open this file in Inno Setup Compiler and press F9, OR
;     - run:  ISCC.exe installer\DataInsightStudio.iss
;  Produces:  dist\DataInsightStudio-Setup.exe
;  (Build the app with PyInstaller FIRST so dist\DataInsightStudio\ exists.)
; ============================================================

#define MyAppName "DataInsight Studio"
#define MyAppVersion "1.0"
#define MyAppPublisher "Mxnnzhere"
#define MyAppExeName "DataInsightStudio.exe"

[Setup]
AppId={{8F3C1E2A-5B6D-4C7E-9A1F-2B3C4D5E6F70}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppVerName={#MyAppName} {#MyAppVersion}
DefaultDirName={autopf}\DataInsight Studio
DefaultGroupName=DataInsight Studio
DisableProgramGroupPage=yes
DisableWelcomePage=no
OutputDir=..\dist
OutputBaseFilename=DataInsightStudio-Setup
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}

; ---- polished, modern, branded wizard ----
WizardStyle=modern
WizardSizePercent=110
WizardImageFile=assets\wizard_large.bmp
WizardSmallImageFile=assets\wizard_small.bmp
WizardImageStretch=yes
ShowLanguageDialog=no

Compression=lzma2/max
SolidCompression=yes
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Messages]
WelcomeLabel1=Welcome to %1
WelcomeLabel2=This will install %1 on your computer — a premium, 100%% offline data analytics studio.%n%nClose other applications, then click Next to continue.

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
Source: "..\dist\DataInsightStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\DataInsight Studio"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall DataInsight Studio"; Filename: "{uninstallexe}"
Name: "{autodesktop}\DataInsight Studio"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch DataInsight Studio now"; Flags: nowait postinstall skipifsilent
