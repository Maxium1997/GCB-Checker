"""安全性設定的中文名稱對照（帳戶原則、使用者權限、進階稽核、防火牆）。

名稱取自 Windows 繁體中文版的原則編輯器，與 TWGCB 說明文件一致。
"""

ACCOUNT_POLICY = {
    "密碼最短使用期限": "MinimumPasswordAge",
    "密碼最長使用期限": "MaximumPasswordAge",
    "最小密碼長度": "MinimumPasswordLength",
    "密碼必須符合複雜性需求": "PasswordComplexity",
    "強制執行密碼歷程記錄": "PasswordHistorySize",
    "使用可還原的加密來存放密碼": "ClearTextPassword",
    "帳戶鎖定閾值": "LockoutBadCount",
    "重設帳戶鎖定計數器的時間間隔": "ResetLockoutCount",
    "帳戶鎖定期間": "LockoutDuration",
}

# 「安全性選項」中存在 [System Access] 而非登錄檔的項目
SYSTEM_ACCESS_OPTIONS = {
    "帳戶:Administrator帳戶狀態": "EnableAdminAccount",
    "帳戶:Guest帳戶狀態": "EnableGuestAccount",
    "帳戶:重新命名系統管理員帳戶": "NewAdministratorName",
    "帳戶:重新命名來賓帳戶名稱": "NewGuestName",
    "網路存取:允許匿名SID/名稱轉譯": "LSAAnonymousNameLookup",
    "網路安全性:強制限制登入時數": "ForceLogoffWhenHourExpire",
    "網路安全性:登入時數到期時，強制登出": "ForceLogoffWhenHourExpire",
}

# 改名類項目：GCB 範例值只是示意，判定標準是「不得維持預設名稱」
RENAME_DEFAULTS = {
    "NewAdministratorName": "Administrator",
    "NewGuestName": "Guest",
}

USER_RIGHTS = {
    "從網路存取這台電腦": "SeNetworkLogonRight",
    "當成作業系統的一部分": "SeTcbPrivilege",
    "調整處理程序的記憶體配額": "SeIncreaseQuotaPrivilege",
    "允許本機登入": "SeInteractiveLogonRight",
    "允許透過遠端桌面服務登入": "SeRemoteInteractiveLogonRight",
    "備份檔案及目錄": "SeBackupPrivilege",
    "略過周遊檢查": "SeChangeNotifyPrivilege",
    "變更系統時間": "SeSystemtimePrivilege",
    "變更時區": "SeTimeZonePrivilege",
    "建立權杖物件": "SeCreateTokenPrivilege",
    "建立通用物件": "SeCreateGlobalPrivilege",
    "建立永久共用物件": "SeCreatePermanentPrivilege",
    "建立符號連結": "SeCreateSymbolicLinkPrivilege",
    "偵錯程式": "SeDebugPrivilege",
    "拒絕從網路存取這台電腦": "SeDenyNetworkLogonRight",
    "拒絕以批次工作登入": "SeDenyBatchLogonRight",
    "拒絕以服務方式登入": "SeDenyServiceLogonRight",
    "拒絕本機登入": "SeDenyInteractiveLogonRight",
    "拒絕透過遠端桌面服務登入": "SeDenyRemoteInteractiveLogonRight",
    "讓電腦及使用者帳戶受信賴，以進行委派": "SeEnableDelegationPrivilege",
    "強制從遠端系統進行關閉": "SeRemoteShutdownPrivilege",
    "產生安全性稽核": "SeAuditPrivilege",
    "在驗證後模擬用戶端": "SeImpersonatePrivilege",
    "增加處理程序工作組": "SeIncreaseWorkingSetPrivilege",
    "增加排程優先順序": "SeIncreaseBasePriorityPrivilege",
    "載入及解除載入裝置驅動程式": "SeLoadDriverPrivilege",
    "存取認證管理員作為信任的呼叫者": "SeTrustedCredManAccessPrivilege",
    "鎖定記憶體中的分頁": "SeLockMemoryPrivilege",
    "以批次工作登入": "SeBatchLogonRight",
    "以服務方式登入": "SeServiceLogonRight",
    "管理稽核及安全性記錄檔": "SeSecurityPrivilege",
    "修改物件標籤": "SeRelabelPrivilege",
    "修改韌體環境值": "SeSystemEnvironmentPrivilege",
    "執行磁碟區維護工作": "SeManageVolumePrivilege",
    "監視單一處理程序": "SeProfileSingleProcessPrivilege",
    "監視系統效能": "SeSystemProfilePrivilege",
    "取代處理程序等級權杖": "SeAssignPrimaryTokenPrivilege",
    "還原檔案及目錄": "SeRestorePrivilege",
    "關閉系統": "SeShutdownPrivilege",
    "取得檔案或其他物件的擁有權": "SeTakeOwnershipPrivilege",
    "同步處理目錄服務資料": "SeSyncAgentPrivilege",
    "建立分頁檔": "SeCreatePagefilePrivilege",
}

# 進階稽核原則：中文名稱 → audit.csv 的英文子類別名稱
AUDIT_SUBCATEGORIES = {
    "稽核驗證認證": "audit credential validation",
    "稽核認證驗證": "audit credential validation",
    "稽核電腦帳戶管理": "audit computer account management",
    "稽核其他帳戶管理事件": "audit other account management events",
    "稽核安全性群組管理": "audit security group management",
    "稽核使用者帳戶管理": "audit user account management",
    "稽核建立處理程序": "audit process creation",
    "稽核處理程序建立": "audit process creation",
    "稽核pnp活動": "audit pnp activity",
    "稽核帳戶鎖定": "audit account lockout",
    "稽核登出": "audit logoff",
    "稽核登入": "audit logon",
    "稽核特殊登入": "audit special logon",
    "稽核群組成員資格": "audit group membership",
    "稽核其他登入/登出事件": "audit other logon/logoff events",
    "稽核抽取式存放裝置": "audit removable storage",
    "稽核詳細的檔案共用": "audit detailed file share",
    "稽核檔案共用": "audit file share",
    "稽核其他物件存取事件": "audit other object access events",
    "稽核稽核原則變更": "audit audit policy change",
    "稽核驗證原則變更": "audit authentication policy change",
    "稽核授權原則變更": "audit authorization policy change",
    "稽核mpssvc規則層級原則變更": "audit mpssvc rule-level policy change",
    "mpssvc規則層級原則變更": "audit mpssvc rule-level policy change",
    "稽核其他原則變更事件": "audit other policy change events",
    "稽核機密特殊權限使用": "audit sensitive privilege use",
    "稽核ipsec驅動程式": "audit ipsec driver",
    "稽核其他系統事件": "audit other system events",
    "稽核安全性狀態變更": "audit security state change",
    "稽核安全性系統延伸": "audit security system extension",
    "稽核系統完整性": "audit system integrity",
}

FIREWALL_PROFILES = {"網域": "DomainProfile", "私人": "PrivateProfile", "公用": "PublicProfile"}

# 設定名稱 → (子機碼, 值名稱)
FIREWALL_SETTINGS = {
    "防火牆狀態": ("", "EnableFirewall"),
    "輸入連線": ("", "DefaultInboundAction"),
    "輸出連線": ("", "DefaultOutboundAction"),
    "顯示通知": ("", "DisableNotifications"),
    "允許單點傳播回應": ("", "DisableUnicastResponsesToMulticastBroadcast"),
    "套用本機防火牆規則": ("", "AllowLocalPolicyMerge"),
    "套用本機連線安全性規則": ("", "AllowLocalIPsecPolicyMerge"),
    "名稱": ("Logging", "LogFilePath"),
    "大小限制": ("Logging", "LogFileSize"),
    "記錄丟棄的封包": ("Logging", "LogDroppedPackets"),
    "記錄成功的連線": ("Logging", "LogSuccessfulConnections"),
}

FIREWALL_KEY = r"SOFTWARE\Policies\Microsoft\WindowsFirewall"

# 部分 GPO 報表是英文版，這些安全性選項需以中文名稱補上登錄位置
SECURITY_OPTION_PATHS = {
    "稽核:稽核通用系統物件的存取": r"MACHINE\System\CurrentControlSet\Control\Lsa\AuditBaseObjects",
    "稽核:稽核備份與還原權限的使用": r"MACHINE\System\CurrentControlSet\Control\Lsa\FullPrivilegeAuditing",
    "稽核:強制執行稽核原則子類別設定(Windows Vista或更新版本)以覆寫稽核原則類別設定":
        r"MACHINE\System\CurrentControlSet\Control\Lsa\SCENoApplyLegacyAuditPolicy",
    "稽核:當無法記錄安全性稽核時，系統立即關機": r"MACHINE\System\CurrentControlSet\Control\Lsa\CrashOnAuditFail",
    "互動式登入:不要顯示上次登入": r"MACHINE\Software\Microsoft\Windows\CurrentVersion\Policies\System\DontDisplayLastUserName",
}

# 已從目前微軟 ADMX 移除、但 GCB 仍列管的系統管理範本（期望值仍取自 GPO）
LEGACY_POLICIES = {
    "防止從網際網路擷取裝置中繼資料": [("HKLM", r"Software\Policies\Microsoft\Windows\Device Metadata", "PreventDeviceMetadataFromNetwork")],
    "啟用/停用PrefTrack": [("HKLM", r"Software\Policies\Microsoft\Windows\WDI\{9c5a40da-b965-4fc3-8781-88dd50a6299d}", "ScenarioExecutionEnabled")],
    "關閉Windows Mail應用程式": [("HKLM", r"Software\Policies\Microsoft\Windows Mail", "ManualLaunchAllowed")],
    "關閉社群功能": [("HKLM", r"Software\Policies\Microsoft\Windows Mail", "DisableCommunities")],
    "關閉遊戲資訊下載": [("HKLM", r"Software\Policies\Microsoft\Windows\GameUX", "DownloadGameInfo")],
    "關閉遊戲更新": [("HKLM", r"Software\Policies\Microsoft\Windows\GameUX", "GameUpdateOptions")],
}
