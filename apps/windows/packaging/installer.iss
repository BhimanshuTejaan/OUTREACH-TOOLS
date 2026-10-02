#define AppVersion "0.1.0-rc1"
[Setup]
AppId={{A895953B-5899-4252-BDEA-40C1C48C2EE0}
AppName=Outreach Machine
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\OutreachMachine
DefaultGroupName=Outreach Machine
PrivilegesRequired=lowest
OutputDir=..\..\..\releases\windows\0.1.0-rc1
OutputBaseFilename=OutreachMachine-Setup
SetupIconFile=..\resources\OutreachMachine.ico
UninstallDisplayIcon={app}\OutreachMachine.exe
Compression=lzma2/fast
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
CloseApplications=yes
WizardStyle=modern
InfoBeforeFile=..\..\..\releases\windows\0.1.0-rc1\README.txt
[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
[Files]
Source: "..\dist\OutreachMachine\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "ggml-small.en.bin"
Source: "..\resources\ggml-small.en.bin"; DestDir: "{localappdata}\OutreachMachine\models"; Flags: ignoreversion uninsneveruninstall
Source: "..\..\..\releases\windows\0.1.0-rc1\README.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\..\releases\windows\0.1.0-rc1\VERSION.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\..\releases\windows\0.1.0-rc1\CLEAN-MACHINE-TEST.txt"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{group}\Outreach Machine"; Filename: "{app}\OutreachMachine.exe"
Name: "{autodesktop}\Outreach Machine"; Filename: "{app}\OutreachMachine.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\OutreachMachine.exe"; Description: "Open Outreach Machine"; Flags: nowait postinstall skipifsilent
[UninstallRun]
Filename: "{app}\OutreachMachine.exe"; Parameters: "--quit"; Flags: runhidden waituntilterminated; RunOnceId: "StopOutreachMachine"
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "OutreachMachine"; Flags: uninsdeletevalue
[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    SuppressibleMsgBox('Outreach Machine has stopped. Your access code and model are kept in your Windows user data folder so reinstalling can reuse them. Remove the OutreachMachine folder in Local AppData if you want to remove that saved data too.', mbInformation, MB_OK, IDOK);
end;
