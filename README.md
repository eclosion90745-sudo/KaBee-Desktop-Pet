# KaBee 桌面寵物

KaBee 是 Windows 桌面寵物，可以走動、被拖曳、餵食和睡覺。飽食度與心情會影響待機動畫，互動會累積親密度和成就。

## 下載與執行

從此專案的 GitHub Releases 下載 Windows ZIP，完整解壓縮後執行 `KaBeeDesktopPet.exe`。操作方式見 [Windows 使用說明](README_一鍵執行版.txt)。

## 本機開發與建置

使用 64 位元 Python 3.10 以上。GitHub Actions 使用 Python 3.12。

```powershell
python -m pip install -r requirements.txt
python desktop_pet.py
```

在 Windows 執行 `build_windows.bat`，產出的 EXE 會出現在 `dist`。建置所用的套件版本在 `requirements-build.txt`，也可手動執行：

```powershell
python -m pip install -r requirements-build.txt
python tests/test_update_and_assets.py
python tests/test_gui_smoke.py
python -m PyInstaller --noconfirm --clean KaBeeDesktopPet.spec
```

## 發布與更新

將原始碼提交至 GitHub，並保留 `.github/workflows/windows-release.yml`。準備發版時，推送 `v1.1.0` 這類標籤，或手動執行 **Windows Build and Release** 並填入 `1.1.0` 這類版本號。流程會在 Windows 測試、建置並發布 Windows ZIP、單獨的 EXE 與 `update.json`。每次發布請使用尚未使用的版本號。

GitHub Actions 會在建置時填入此儲存庫的 Releases 更新網址。供一般使用者使用的更新來源需要能匿名讀取。本機版本預設沒有更新來源。若要測試指定來源，可以在 EXE 同一資料夾放入 `update_config.json`，填入 `manifest_url` 的 HTTPS 網址。

使用者在右鍵選單選擇「檢查更新」並同意安裝後，KaBee 會核對下載檔案的 SHA-256，再替換 EXE 並重新啟動。EXE 所在的資料夾必須可寫入。更新替換失敗時，可在 `%LOCALAPPDATA%\KaBeeDesktopPet\updates` 查看記錄。
