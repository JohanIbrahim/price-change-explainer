; pcx.iss - Inno Setup script for the Windows installer (SUBMISSION.md section 3).
; Build: .venv\Scripts\python.exe installer\build.py, then
;   "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DAppVersion=1.0.0 installer\pcx.iss
; Output: installer\Output\PriceChangeExplainer-Setup-<version>.exe
; Installs for the current user only (no administrator rights needed). The user's settings (key, folders) and run log
; live in %APPDATA%\PriceChangeExplainer, outside the install folder, so updates keep them.

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{3F2A9C61-5D84-4E1B-B7A2-91C4D6E0F812}
AppName=Price Change Explainer
AppVersion={#AppVersion}
AppPublisher=SHRDC Capstone 1
DefaultDirName={autopf}\PriceChangeExplainer
DefaultGroupName=Price Change Explainer
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=Output
OutputBaseFilename=PriceChangeExplainer-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
LicenseFile=..\LICENSE
UninstallDisplayName=Price Change Explainer
UninstallDisplayIcon={app}\PriceChangeExplainer.exe
CloseApplications=yes

[Files]
Source: "dist\PriceChangeExplainer\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Price Change Explainer"; Filename: "{app}\PriceChangeExplainer.exe"; WorkingDir: "{app}"; Comment: "Why did a product's price change?"
Name: "{autodesktop}\Price Change Explainer"; Filename: "{app}\PriceChangeExplainer.exe"; WorkingDir: "{app}"; Comment: "Why did a product's price change?"

[Run]
Filename: "{app}\PriceChangeExplainer.exe"; Description: "Start the Price Change Explainer now"; Flags: postinstall nowait skipifsilent

[Code]
// The uninstaller asks whether to remove the user's data too. The default answer is No.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    // SuppressibleMsgBox: a silent uninstall (/SUPPRESSMSGBOXES) takes the safe answer, No, instead of waiting
    if SuppressibleMsgBox('Also remove my data (settings with the AI key, and the run log)?',
              mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
      DelTree(ExpandConstant('{userappdata}\PriceChangeExplainer'), True, True, True);
end;
