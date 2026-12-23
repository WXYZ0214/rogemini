熊貓輔助腳本說明
=============================================

在日常維護 Pandas 的過程中, 有大量重複的工作需要被經常執行, 這些工作通常都有既定的流程或者固定的模式.

爲了便於提高工作效率, 我們實現了一些輔助腳本用來進行大量的半自動化工作.

腳本功能簡介
--------------------------------------------

- 使用 `imple_translate.py` 可以根據對照表快速翻譯部分 DB 信息


- 使用 `dawn_compile.py` 可以執行發佈新版本之前的編譯工作
- 使用 `dawn_symstore.py` 可以將 `dawn_compile.py` 生成的符號文件歸檔
- 使用 `dawn_publish.py` 可以構建發佈新版本使用的壓縮包 (包括自動漢化)


可預見的未來我們還會陸續的添加各種不同的半自動輔助腳本,

這些腳本使用 Python 3.x 版本進行編寫, 你需要安裝 Python 系統才能理解這些腳本.

第一步: 下載 Python 3.x
--------------------------------------------

請直接前往 https://www.python.org/downloads/windows/ 下載安裝程序.

通常我們優先選用版本號較高的穩定版本(Stable Releases).

- 若您是 64 位系統, 下載 `Windows x86-64 executable installer` 即可.
- 若您是 32 位系統, 下載 `Windows x86 executable installer` 就可以了.

第二步: 安裝 Python 3.x
--------------------------------------------

下載完成安裝程序後, 直接運行啓動它, 在第一個界面中按以下說明進行安裝:

![第一步](./doc/images/python_installer/1.png)

若您是第一次安裝, 那麼安裝完成到末尾會有一個選項, 需要您啓用它:

![第二步](./doc/images/python_installer/2.png)

最終如果你看到如下圖的選項, 那麼就說明安裝過程已經成功結束了:

![第三步](./doc/images/python_installer/3.png)

第三步: 確認 Python 能正常工作
--------------------------------------------

安裝完成之後, 打開一個新的 `終端` 或者 `cmd` 窗口, 輸入以下兩個指令進行測試.

我們先輸入以下指令來測試 python 指令是否可用:

```
python --version
```

如果 python 指令可用, 那麼會顯示當前安裝的 python 版本號. 例如:

```
C:\Users\Sean>python --version
Python 3.7.1
```

接下來我們輸入以下指令來測試 pip 指令是否可用:

```
pip --version
```

如果 pip 指令可用, 那麼會顯示當前安裝的 pip 版本號和安裝位置. 例如:

```
C:\Users\Sean>pip --version
pip 19.1.1 from c:\users\sean\appdata\local\programs\python\python37\lib\site-packages\pip (python 3.7)
```

第四步: 試試執行某個腳本
--------------------------------------------

當上述步驟全部準備完畢之後, 就可以運行我們的輔助腳本了.

### Windows

直接雙擊 `tools\python` 目錄中某一個你感興趣的腳本文件 (例如: `dawn_compile.py`), 第一次程序會自動安裝必要的依賴, 它會自動檢查並安裝 `pipenv` 且會自動運行 `pipenv install` 來安裝或更新虛擬環境:

![自動安裝依賴](./doc/images/python_screeshot/1.png)

若有卡頓請稍作等待, 如果程序執行一切順利, 你就會看到紅色的 Pandas 腳本歡迎界面:

![成功啓動腳本](./doc/images/python_screeshot/2.png)

關於依賴更新: 程序已經處理好了一切, 現在你什麼都不用管, 該更新的時候程序會自動更新.

### Linux

如果您使用 Linux 系統, 那麼我們相信您應該有非常豐富的計算機知識.

1. 請使用 `pip install pipenv` 安裝 `pipenv`
2. 使用 `cd` 指令切換到 `tools\python` 目錄
3. 執行 `pipenv install` 完成虛擬環境的初始化工作

以後若需要運行輔助腳本, 則在 `tools\python` 目錄下使用 `pipenv shell` 進入虛擬環境的 Shell 並使用 `python dawn_compile.py` 這樣的方式來運行腳本即可.

如果您喜歡, 也可以直接使用 `pipenv run dawn_compile.py` 來運行腳本. 更多關於 `pipenv` 的使用方法可以查閱官方文檔.

關於依賴更新: 若你發現缺少某些庫文件或者看到 `Pipfile.lock` 文件有了更新, 可以在 `tools\python` 目錄下使用 `pipenv sync` 或者 `pipenv install` 來更新依賴.
