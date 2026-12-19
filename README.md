# Arsenal Patch

**한국어 설명은 [아래](#한국어-설명)에 있어요.**

Makes the clothing, weapons and equipment of an Arma Reforger server's mods show up in the arsenal: clothes, guns, weapon attachments, grenades, mines, medical items, radios, night vision, pouches, armbands, navigation gear and drones.

**Why items are missing:** an arsenal only shows items that are written in a list called an *entity catalog*. Many mods add clothes, guns and gear but never add them to that list, so you can find them in the editor but never in the arsenal.

**What this tool does:** it looks through all the server's mods, finds every item that is not in any list, and makes a small extra mod (a *patch*) that adds them. The server loads that patch like any other mod. Nothing new runs during the game.

---

## Part 1. Install (once)

### 1-1. Arma Reforger Tools

1. Open **Steam** and go to **Library**.
2. In the drop-down at the top left, tick **Tools** (or type "Arma Reforger Tools" in the search box).
3. Install **Arma Reforger Tools**. It is free if you own Arma Reforger.
4. Start it once and close it, so it finishes its first setup.

![Arma Reforger Tools in the Steam library](docs/steam_tools.png)

### 1-2. Python

1. Go to <https://www.python.org/downloads/>. Under the big yellow button, click the link **"Or get the standalone installer for Python 3.x.x"** (red box below). The yellow "install manager" also works, but the steps below are for the standalone installer.
2. Run the downloaded file. **On the first screen, tick "Add python.exe to PATH"** at the bottom. This is the most common mistake: without it the tool cannot start.
3. Press **Install Now** and wait until it says it is done.

![python.org download page](docs/python_download.png)

### 1-3. This tool

1. At the top of this GitHub page press the green **Code** button, then **Download ZIP**.
2. Right-click the downloaded ZIP and choose **Extract All**. Put it somewhere easy, for example `Documents\ArsenalPatch`.
3. Open the extracted folder **`arsenal-patch-main`**. If there is another `arsenal-patch-main` folder inside, open that one too: you should see `ArsenalPatch.bat`.

![Code > Download ZIP](docs/github_zip.png)

### 1-4. Get the server's mod list onto this PC

The tool needs to know which mods the server runs, and those mods must be downloaded on this PC. Pick the way that suits you:

- **You run the server (recommended):** you need nothing extra. In Part 2 you pick the server's **`config.json`**, the same file the server starts with. Copy it to this PC if the server is elsewhere. Mods listed there that need other mods are followed automatically. If the mods are not downloaded on this PC yet, either point **Extra mods folder** at the server's `addons` folder (when the server runs on this PC), or do the next option once.
- **You play on the server:** start Arma Reforger and **join the server**. Wait until you are in (the deploy screen is enough), then quit. This downloads the mods and writes their list into the game's log file, which the tool reads.

---

## Part 2. Make the patch

1. In that folder, **double-click `ArsenalPatch.bat`**. A window called *Arsenal Patch* opens.
   - If Windows shows "Windows protected your PC", press **More info**, then **Run anyway**.
2. Check the four parts of the window from top to bottom:

| Part | What to do |
|---|---|
| **1. Folders** | Four paths are found for you, each with a green ✔ or a red ✖. If one is red, press `...` and pick it: **Workbench program** = `ArmaReforgerWorkbenchSteamDiag.exe` (in `steamapps\common\Arma Reforger Tools\Workbench`), **Game 'addons' folder** = `addons` in `steamapps\common\Arma Reforger`, **Game logs folder** = `Documents\My Games\ArmaReforger\logs`, **Workbench profile folder** = `Documents\My Games\ArmaReforgerWorkbench\profile`. |
| **2. Server mod list** | **Server's config.json:** press `...` and pick the server's `config.json`. A green line says how many mods it needs and that all are on this PC; a red line names the missing ones. **Or Game log:** pick the line that says **`server: <your server's name>`** (the newest is already picked; press **Refresh** if you just joined). |
| **3. Patch addon** | **Title:** the name players will see, e.g. `My Server Arsenal Patch`. **ID:** a short name with only English letters and digits, no spaces, e.g. `MyServerArsenalPatch`. **Output folder:** where the patch is saved. You can keep it. |
| Buttons | Press **Generate**. |

![The Arsenal Patch window after Generate](docs/gui_main.png)

3. Wait 1-2 minutes. Workbench runs in the background; you do not see its window. The **Log** tab shows the progress.

   ![Log tab while generating](docs/gui_log.png)
4. When it is done, look at the two tabs:
   - **Before / after:** how many items of each type (helmets, shirts, rifles...) there were, and how many the patch adds. On the right, the same per mod.
   - **Added items:** every item the patch adds. Use **Search** or **Mod** to find things.
5. **Leaving items out (optional):** click the box in the **In** column (or double-click a row) so it becomes empty, then press **Rebuild with my changes**. This takes a few seconds; Workbench does not run again. **Exclude shown** / **Include shown** do it for everything in the current search.

6. **Changing an item's category (optional):** the tool picks each item's category the way the game files its own items (for example mines go under **EXPLOSIVES**, like the game's mines). To put an item somewhere else, select it (Ctrl or Shift for several), pick a category in **Category for selected items**, press **Set**, then **Rebuild with my changes**. Changed rows are marked `*`. **Back to automatic** undoes it. Your changes are kept when you generate again.

![Added items: one row is left out (empty box) and one category is changed (marked *)](docs/gui_items.png)

**When the server's mods change** (mods added, removed or updated): open the tool and press **Generate** again with the updated `config.json` (or join the server again, press **Refresh** and pick the newest `server:` line). Use the same ID, so the patch keeps its identity and you update the same Workshop item.

---

## Part 3. Put it on the server

Only someone who runs the server can do this.

### 3-1. Test it on your own PC first (recommended)

The reports tell you what the patch adds; a quick look in game tells you it works. Start the server's mission with the patch loaded, deploy, open an arsenal and look for a few items from the **Added items** list.

### 3-2. Upload to the Workshop

1. Start **Arma Reforger Tools**. The project list (*Enfusion Workbench Launcher*) opens.
2. Press **Add Project** (bottom left) and add the existing project: go to the output folder (press **Open patch folder** in the tool to see where it is) and pick **`addon.gproj`**.
3. Double-click the project to open it.
4. **File > Login** and log in with your Bohemia account (needed once).
5. **File > Publish Project**. Fill in the name, a short description and a picture, then publish. When it is done, the Workshop page of the patch shows its **ID** (16 letters and digits, the same as the GUID in the tool's status line).

![Workbench project list: Add Project](docs/wb_launcher.png)

![Workbench: File > Login, then File > Publish Project](docs/wb_publish.png)

### 3-3. Add it to the server

Add the patch to the server's mod list like any other mod. In a dedicated server's `config.json`, add one entry to `game.mods`:

```json
{ "modId": "<the patch GUID>", "name": "My Server Arsenal Patch" }
```

The patch needs the mods its items come from; they are already on the server, because the tool only uses the server's own mods.

---

## Seeing what an item looks like

The list shows file names only. To see an item's picture: select it in **Added items**, press **Copy name** (or Ctrl+C), then paste the name into the **Resource Browser** search box in Arma Reforger Tools (top left). Workbench shows its picture there.

(Workbench keeps those pictures under its own internal names, so the tool cannot show them itself.)

## Another way: Universal Arsenal, and which to pick

[Universal Arsenal](https://reforger.armaplatform.com/workshop/587DBAB14B8C4622) is a Workshop mod that does a similar job **while the game runs**: add it to the server and it finds weapons, clothing and equipment in the loaded mods and puts them in the arsenal.

| | Arsenal Patch (this tool) | Universal Arsenal |
|---|---|---|
| When items are found | Before, on your PC; the result is a patch mod | During the game, by the server |
| When the server's mods change | Press Generate again and upload the patch again | Nothing to do |
| Cost during the game | None: one catalog file | Its page says many mods can slow the first search and opening the inventory |
| Items it may miss | Searches every resource Workbench sees, so it finds items no catalog lists | Its page says some mods' resource databases cannot be searched, so some items may be missed |
| Choosing items | Untick items in the list and rebuild | Game Masters can switch supply costs and faction limits |
| What you need | Arma Reforger Tools, Python, and publishing a Workshop item | Adding one mod |

**Which to pick:** if the server's mods change often and you want the simplest setup, try Universal Arsenal. If the mod list is fairly fixed and loading speed and a complete list matter, use this tool.

The Universal Arsenal column comes from its Workshop page; it has not been tested side by side with this tool.

## Problems and fixes

![A wrong path is shown in red](docs/gui_bad_path.png)

| What happens | Why, and what to do |
|---|---|
| Double-clicking `ArsenalPatch.bat` shows a black window that closes, or opens the Microsoft Store | Python is missing or not on PATH. Run the Python installer again, choose **Modify**, and make sure **Add Python to environment variables** is ticked. Restart the PC. |
| A line in **1. Folders** is red | That path is wrong or empty; the red text says what to pick. Press `...` and pick it, or press **Auto-detect**. Then press **Check paths**: every line should be green. |
| Red line under **config.json**: "N not on this PC" | Those mods are not downloaded here. Point **Extra mods folder** at the server's `addons` folder, or join the server once so the game downloads them. |
| **2. Server mod list** has no `server:` line | The tool has not seen you join a server yet. Join the server, wait for the deploy screen, quit, and press **Refresh**. Only the last 15 game sessions are read. |
| "N mods are not downloaded" | Some of the server's mods are not on this PC (maybe you deleted them). Join the server again so the game downloads them. |
| "Workbench could not load the project or compile scripts" | Usually a broken or half-updated mod. Join the server again to update the mods, close any open Workbench, and try again. The message names a log file with the details. |
| Nothing happens for more than 20 minutes | The tool stops Workbench by itself after 20 minutes and shows an error. Close other Workbench windows and try again. |
| A weird item is in the list (a part, a test object) | Untick it in **Added items** and press **Rebuild with my changes**. |
| An item shows up under the wrong arsenal category | Change it with **Category for selected items** (Part 2, step 6) and press **Rebuild with my changes**. |
| A loadout editor mod freezes or shows NaN errors when its gun list opens | Some loadout editors build a preview of every gun at once; with a much bigger arsenal one very slow frame can break their camera (seen with Bacon Loadout Editor in the developer build of Workbench). It is a bug in that mod, not in the patch. Leaving out guns you do not need makes it less likely. |

---

## For the curious: how it works

1. **Mod list:** in the game's log (`Documents\My Games\ArmaReforger\logs\...\console.log`) the mods loaded after the line `Server Join Data` are exactly the server's mods.
2. **Generator project:** the tool makes a Workbench project that uses exactly those mods and puts its plugin `ArsenalPatch_CatalogGenerator.c` in it. Then it starts Workbench with `-wbModule=ResourceManager -plugin=ArsenalPatch_CatalogGenerator`, which runs the plugin and closes Workbench.
3. **Plugin:** loads every entity catalog **merged the way the game merges them** (reading the files as text would only see the last mod's copy), then checks every prefab under `Prefabs/Characters/` (clothing), `Prefabs/Weapons/` (weapons, attachments, grenades, explosives) and `Prefabs/Items/` (equipment), plus anything named drone, UAV or FPV in any folder. A prefab that no catalog lists is kept when it can go into the inventory. Its arsenal type comes from its clothing slot or weapon type (worn gear without a main slot, such as night vision, watches, pouches, holsters and helmet add-ons, becomes equipment and armbands become ARMBAND, as in the game's own catalogs; underbarrel launchers are attachments); otherwise from a catalog item built from exactly the same components; otherwise from its folder (medicine, explosives, attachments, grenades), and anything else from the Items folders or a drone becomes plain equipment. Soldiers, vehicles, base prefabs, parts, magazines, mounted guns, tripods, tents, food, test and tutorial objects are skipped. Items it found but could not place are listed in `skipped.tsv` in the report folder.
4. **Patch:** one file, `Configs/EntityCatalog/US/InventoryItems_EntityCatalog_US.conf`, that overrides the vanilla US item catalog by its GUID `5F7EC52FC40A03E2`. The game merges every mod's version of that catalog, so the patch only adds. Items cost 0 supplies. Each arsenal box still shows only the item types it is set up for, so a box made for weapons will not show equipment.
5. **Other factions:** items land in the US catalog. If the server also runs a mod that shares items between factions (for example *All Items To Arsenal*), every faction gets them. Without one, only factions that use the US catalog do.

Command line, if you prefer it:

```powershell
python arsenal_patch.py --list-sessions                                   # found paths + mod lists
python arsenal_patch.py --title "My Arsenal Patch" --id MyArsenalPatch    # make the patch
python arsenal_patch.py --rebuild                                         # after editing excludes.txt or overrides.txt
python arsenal_patch.py --server-config C:\ArmaServer\config.json          # mod list from a server config
python arsenal_patch.py --server-config config.json --mods-dir D:\Server\addons   # extra mods folder
```

Reports are saved in `Documents\My Games\ArmaReforgerWorkbench\ArsenalPatch\reports\<ID>`: `REPORT.md` (what was added), `COMPARE.md` (before vs after), `compare.csv` (every item, opens in Excel), `excludes.txt` (items you left out), `overrides.txt` (categories you changed: prefab, a tab, the category).

---

## 한국어 설명

서버 모드에 들어 있는 **옷, 무기, 장비를 아스널(보급함)에 나오게** 해 주는 도구예요. 옷, 총, 부착물(조준경 등), 수류탄, 지뢰, 의료품, 무전기, 야시경, 파우치, 완장, 항법 장비, 드론까지 찾아요.

**왜 안 보이나요?** 아스널은 *엔티티 카탈로그*라는 목록에 적힌 아이템만 보여 줘요. 그런데 옷이나 총, 장비를 추가하면서 이 목록에는 안 적는 모드가 많아요. 그래서 에디터에는 있는데 아스널에서는 안 보여요.

**이 도구가 하는 일:** 서버 모드를 전부 살펴서 목록에 없는 아이템을 찾고, 그걸 목록에 추가하는 작은 모드(*패치*)를 만들어요. 서버는 이 패치를 다른 모드처럼 불러오기만 하면 돼요. 게임 중에 따로 도는 코드는 없어요.

---

### 1부. 설치 (처음 한 번만)

#### 1-1. Arma Reforger Tools 설치

1. **Steam**을 열고 **라이브러리**로 가요.
2. 왼쪽 위 드롭다운에서 **도구**를 체크해요. (검색창에 "Arma Reforger Tools"를 쳐도 돼요.)
3. **Arma Reforger Tools**를 설치해요. Arma Reforger가 있으면 무료예요.
4. 한 번 실행했다가 닫아요. 첫 설정이 끝나요.

![Steam 라이브러리의 Arma Reforger Tools](docs/steam_tools.png)

#### 1-2. Python 설치

1. <https://www.python.org/downloads/> 에 가서, 큰 노란 버튼 **아래의** **"Or get the standalone installer for Python 3.x.x"** 링크를 눌러요 (아래 그림의 빨간 칸). 노란 "install manager" 버튼도 되지만, 아래 설명은 standalone 설치 파일 기준이에요.
2. 받은 파일을 실행하고, **첫 화면 아래쪽의 "Add python.exe to PATH"를 꼭 체크**해요. 이걸 빼먹는 게 가장 흔한 실수예요. 빼먹으면 도구가 안 켜져요.
3. **Install Now**를 누르고 끝날 때까지 기다려요.

![python.org 다운로드 페이지](docs/python_download.png)

#### 1-3. 이 도구 받기

1. 이 GitHub 페이지 위쪽의 초록색 **Code** 버튼 → **Download ZIP**을 눌러요.
2. 받은 ZIP 파일을 오른쪽 클릭 → **압축 풀기(모두 압축 풀기)**. 찾기 쉬운 곳에 두세요. 예: `문서\ArsenalPatch`
3. 압축 푼 **`arsenal-patch-main`** 폴더를 열어요. 안에 같은 이름의 폴더가 또 있으면 그것도 열어요. `ArsenalPatch.bat`이 보이면 맞아요.

![Code > Download ZIP](docs/github_zip.png)

#### 1-4. 서버 모드 목록 준비하기

도구는 서버가 어떤 모드를 쓰는지 알아야 하고, 그 모드들이 이 PC에 받아져 있어야 해요. 편한 방법을 골라요.

- **서버를 운영한다면 (추천):** 따로 할 일이 없어요. 2부에서 서버가 시작할 때 쓰는 **`config.json`** 파일을 고르면 돼요. 서버가 다른 컴퓨터에 있으면 이 PC로 복사해 오세요. 목록에 있는 모드가 필요로 하는 다른 모드도 자동으로 따라가요. 모드가 이 PC에 아직 없으면, 서버가 이 PC에서 돌 때는 **Extra mods folder**에 서버의 `addons` 폴더를 지정하고, 아니면 아래 방법을 한 번 해요.
- **서버에서 플레이한다면:** Arma Reforger를 켜고 **서버에 접속**해요. 배치 화면까지 들어가면 충분해요. 그다음 게임을 꺼요. 모드가 다운로드되고, 게임 로그에 서버 모드 목록이 남아요. 도구가 이 목록을 읽어요.

---

### 2부. 패치 만들기

1. 그 폴더에서 **`ArsenalPatch.bat`을 더블클릭**해요. *Arsenal Patch* 창이 열려요.
   - "Windows의 PC 보호" 창이 뜨면 **추가 정보** → **실행**을 눌러요.
2. 창을 위에서부터 차례로 확인해요.

| 칸 | 할 일 |
|---|---|
| **1. Folders** | 경로 네 개를 자동으로 찾고, 옆에 초록 ✔ 또는 빨간 ✖를 보여 줘요. **빨간 줄이 있으면** `...`를 눌러 직접 골라요. **Workbench program** = `ArmaReforgerWorkbenchSteamDiag.exe`(위치: `steamapps\common\Arma Reforger Tools\Workbench`), **Game 'addons' folder** = `steamapps\common\Arma Reforger` 안의 `addons`, **Game logs folder** = `문서\My Games\ArmaReforger\logs`, **Workbench profile folder** = `문서\My Games\ArmaReforgerWorkbench\profile`. |
| **2. Server mod list** | **Server's config.json:** `...`를 눌러 서버의 `config.json`을 골라요. 초록 줄은 필요한 모드 수와 전부 이 PC에 있다는 뜻이고, 빨간 줄은 없는 모드 이름을 알려 줘요. **또는 Game log:** **`server: <서버 이름>`**이 붙은 줄을 골라요 (가장 최근 접속이 이미 골라져 있어요. 방금 접속했다면 **Refresh**). |
| **3. Patch addon** | **Title:** 플레이어에게 보일 이름. 예: `My Server Arsenal Patch`. **ID:** 영문과 숫자만, 띄어쓰기 없이. 예: `MyServerArsenalPatch`. **Output folder:** 패치가 저장될 곳. 그대로 둬도 돼요. |
| 버튼 | **Generate**를 눌러요. |

![Generate가 끝난 Arsenal Patch 창](docs/gui_main.png)

3. 1~2분 기다려요. Workbench가 화면에 안 보이게 뒤에서 돌아요. 진행 상황은 **Log** 탭에 나와요.

   ![생성 중의 Log 탭](docs/gui_log.png)
4. 끝나면 두 탭을 보세요.
   - **Before / after:** 종류별(모자, 상의, 소총 등)로 원래 몇 개였고 패치로 몇 개가 늘었는지. 오른쪽은 모드별 숫자예요.
   - **Added items:** 패치가 추가하는 아이템 전체. **Search**나 **Mod**로 찾을 수 있어요.
5. **빼고 싶은 아이템이 있으면 (선택):** **In** 칸의 체크를 눌러 비우고(행을 더블클릭해도 돼요) **Rebuild with my changes**를 눌러요. 몇 초면 끝나요. Workbench는 다시 안 돌아요. **Exclude shown / Include shown**은 지금 검색된 것 전체를 한 번에 빼거나 넣어요.

6. **분류 바꾸기 (선택):** 도구는 게임이 자기 아이템을 나누는 방식을 따라 분류해요(예: 지뢰는 게임 지뢰처럼 **EXPLOSIVES**). 다른 곳에 두고 싶으면 아이템을 고르고(Ctrl이나 Shift로 여러 개), **Category for selected items**에서 분류를 고른 뒤 **Set**, 그다음 **Rebuild with my changes**를 눌러요. 바꾼 줄에는 `*` 표시가 붙어요. **Back to automatic**을 누르면 원래대로 돌아가요. 바꾼 내용은 다시 생성해도 유지돼요.

![Added items: 한 줄은 빠지고(빈 칸) 한 줄은 분류가 바뀐 상태(* 표시)](docs/gui_items.png)

**서버 모드가 바뀌면** (추가, 삭제, 업데이트): 바뀐 `config.json`으로 도구에서 **Generate**를 다시 눌러요 (또는 서버에 다시 접속하고 **Refresh** → 가장 최근 `server:` 줄 → **Generate**). **ID는 그대로** 두세요. 그래야 같은 패치로 인식돼서 같은 워크숍 항목을 업데이트할 수 있어요.

---

### 3부. 서버에 반영하기

서버를 운영하는 사람만 할 수 있어요.

#### 3-1. 먼저 내 PC에서 확인 (권장)

리포트로 무엇이 들어가는지 알 수 있지만, 게임에서 한 번 보면 확실해요. 서버 미션을 패치와 함께 켜고, 배치해서 아스널을 열고, **Added items** 목록의 아이템 몇 개가 보이는지 확인해요.

#### 3-2. 워크숍에 올리기

1. **Arma Reforger Tools**를 켜요. 프로젝트 목록(*Enfusion Workbench Launcher*)이 나와요.
2. 왼쪽 아래 **Add Project**를 눌러 기존 프로젝트를 추가해요. 출력 폴더로 가서(도구의 **Open patch folder** 버튼으로 위치를 볼 수 있어요) **`addon.gproj`**를 골라요.
3. 그 프로젝트를 더블클릭해서 열어요.
4. **File > Login**으로 Bohemia 계정에 로그인해요 (처음 한 번).
5. **File > Publish Project**를 골라요. 이름, 짧은 설명, 사진을 넣고 올려요. 다 되면 워크숍 페이지에 패치의 **ID**(영문·숫자 16자리, 도구 상태 줄의 GUID와 같아요)가 보여요.

![Workbench 프로젝트 목록: Add Project](docs/wb_launcher.png)

![Workbench: File > Login, 그다음 File > Publish Project](docs/wb_publish.png)

#### 3-3. 서버 모드 목록에 추가

다른 모드처럼 서버 모드 목록에 넣으면 돼요. 전용 서버의 `config.json`이라면 `game.mods`에 한 줄 추가해요.

```json
{ "modId": "<패치 GUID>", "name": "My Server Arsenal Patch" }
```

패치는 아이템이 들어 있는 원래 모드들이 필요한데, 서버 모드만으로 만들었으니 이미 서버에 다 있어요.

---

### 아이템 모습 보기

목록에는 파일 이름만 나와요. 모습을 보려면 **Added items**에서 아이템을 고르고 **Copy name**(또는 Ctrl+C)을 누른 뒤, Arma Reforger Tools 왼쪽 위 **Resource Browser** 검색창에 붙여 넣어요. 워크벤치가 그 아이템 그림을 보여 줘요.

(워크벤치는 그림을 자체 내부 이름으로 저장해서, 도구가 직접 보여 줄 수는 없어요.)

### 다른 방법: Universal Arsenal과 비교

[Universal Arsenal](https://reforger.armaplatform.com/workshop/587DBAB14B8C4622)은 비슷한 일을 **게임 중에** 하는 워크숍 모드예요. 서버에 추가만 하면, 로드된 모드에서 무기·옷·장비를 찾아 아스널에 넣어 줘요.

| | Arsenal Patch (이 도구) | Universal Arsenal |
|---|---|---|
| 찾는 시점 | 미리 PC에서 찾아서 패치 모드로 만들어요 | 게임 중에 서버가 찾아요 |
| 서버 모드가 바뀌면 | Generate를 다시 누르고 패치를 다시 올려요 | 할 일 없어요 |
| 게임 중 부담 | 없어요 (카탈로그 파일 하나) | 모드가 많으면 처음 탐색과 인벤토리 열기가 느려질 수 있다고 모드 페이지에 적혀 있어요 |
| 빠지는 아이템 | 워크벤치가 보는 모든 리소스를 훑어서, 어느 카탈로그에도 없는 아이템까지 찾아요 | 일부 모드는 리소스 DB를 검색할 수 없어서 빠지는 아이템이 있을 수 있다고 적혀 있어요 |
| 아이템 고르기 | 목록에서 체크를 풀고 다시 만들어요 | GM이 보급 비용과 진영 제한을 켜고 꺼요 |
| 준비물 | Arma Reforger Tools, Python, 워크숍 업로드 | 모드 추가 하나 |

**고르는 법:** 모드를 자주 바꾸고 설정을 간단히 하고 싶다면 Universal Arsenal을 써 보세요. 모드 구성이 비교적 고정돼 있고, 로딩 성능과 빠짐없는 목록이 중요하다면 이 도구가 맞아요.

Universal Arsenal 쪽 내용은 모드 페이지 설명 기준이고, 이 도구와 나란히 시험해 보지는 않았어요.

### 막힐 때

![틀린 경로는 빨간색으로 표시돼요](docs/gui_bad_path.png)

| 증상 | 이유와 해결 |
|---|---|
| `ArsenalPatch.bat`을 누르면 검은 창이 떴다 사라지거나 Microsoft Store가 열려요 | Python이 없거나 PATH에 안 들어갔어요. Python 설치 파일을 다시 실행해서 **Modify** → **Add Python to environment variables**를 체크하고, PC를 재시작해요. |
| **1. Folders**에 빨간 줄이 있어요 | 그 경로가 틀렸거나 비어 있어요. 빨간 글씨가 무엇을 골라야 하는지 알려 줘요. `...`로 고르거나 **Auto-detect**를 누른 뒤, **Check paths**를 눌러 전부 초록색인지 확인해요. |
| **config.json** 아래 빨간 줄: "N not on this PC" | 그 모드들이 이 PC에 없어요. **Extra mods folder**에 서버의 `addons` 폴더를 지정하거나, 서버에 한 번 접속해서 게임이 받게 해요. |
| **2. Server mod list**에 `server:` 줄이 없어요 | 서버 접속 기록이 아직 없어요. 서버에 접속해서 배치 화면까지 간 다음 게임을 끄고 **Refresh**를 눌러요. 최근 15번의 게임 실행 기록만 읽어요. |
| "N mods are not downloaded" | 서버 모드 일부가 이 PC에 없어요 (지웠을 수도 있어요). 서버에 다시 접속하면 게임이 받아요. |
| "Workbench could not load the project or compile scripts" | 대개 모드가 덜 받아졌거나 깨진 경우예요. 서버에 다시 접속해 모드를 업데이트하고, 열려 있는 Workbench를 닫고 다시 해 보세요. 메시지에 자세한 로그 파일 위치가 나와요. |
| 20분이 넘어도 안 끝나요 | 20분이 지나면 도구가 Workbench를 알아서 끄고 오류를 보여 줘요. 다른 Workbench 창을 닫고 다시 해 보세요. |
| 이상한 아이템(부품, 테스트용)이 목록에 있어요 | **Added items**에서 체크를 풀고 **Rebuild with my changes**를 눌러요. |
| 아이템이 아스널의 엉뚱한 분류에 있어요 | **Category for selected items**로 분류를 바꾸고(2부 6번) **Rebuild with my changes**를 눌러요. |
| 로드아웃 에디터 모드에서 총기 목록을 열면 멈추거나 NaN 오류가 나요 | 일부 로드아웃 에디터는 총기 미리보기를 한꺼번에 만들어요. 아스널이 크게 늘면 한 프레임이 아주 느려져 카메라 계산이 깨질 수 있어요 (Workbench 개발자 빌드에서 Bacon Loadout Editor로 확인). 패치가 아니라 그 모드의 버그예요. 필요 없는 총을 빼면 덜 일어나요. |

### 알아둘 점

- 아이템은 미국(US) 카탈로그에 들어가요. 서버에 진영끼리 아이템을 공유하는 모드(예: *All Items To Arsenal*)가 있으면 모든 진영에서 보여요. 없으면 US 카탈로그를 쓰는 진영에서만 보여요.
- 추가된 아이템의 보급 비용은 0이에요.
- 분류는 게임이 자기 아이템을 나누는 방식을 따라요. 착용 장비 중 주 슬롯이 없는 것(야시경, 시계, 파우치, 권총집, 헬멧 부착물)은 장비(EQUIPMENT), 완장은 ARMBAND, 총열 아래 유탄발사기는 부착물, 지뢰·폭약은 EXPLOSIVES로 들어가요.
- 아스널 상자마다 보여 주는 종류가 정해져 있어요. 무기 전용 상자에는 장비가 나오지 않아요.
- 리포트 위치: `문서\My Games\ArmaReforgerWorkbench\ArsenalPatch\reports\<ID>`. `REPORT.md`(추가된 것), `COMPARE.md`(전후 비교), `compare.csv`(전체 목록, 엑셀로 열림), `excludes.txt`(뺀 아이템), `overrides.txt`(바꾼 분류).
