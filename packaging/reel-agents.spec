# PyInstaller build of the installed app: pyinstaller packaging/reel-agents.spec (from the repo root, after `npm run build --prefix web`)
import os
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

root = os.path.abspath(os.path.join(SPECPATH, ".."))
assert os.path.exists(os.path.join(root, "reelagents/webui/index.html")), "Build the setup page first: npm ci --prefix web && npm run build --prefix web"
datas = [(os.path.join(root, "reelagents/webui"), "reelagents/webui"), (os.path.join(root, "config.example.yaml"), "."), (os.path.join(root, "channels"), "channels")]
datas += [(os.path.join(root, "deploy", f), "deploy") for f in ("desktop.sh", "ROUTINE_PROMPT.txt", "cloud-setup.sh")]
datas += [(os.path.join(root, "studio/kit/fonts"), "studio/kit/fonts")]  # lettering on the style pictures
datas += [(os.path.join(root, "reelagents/house"), "reelagents/house")]  # pictures of the looks taken from finished reels
datas += [(os.path.join(root, "reelagents/mix.py"), "reelagents"), (os.path.join(root, "CLAUDE.md"), ".")]  # sent along with cloud jobs that record their own voice
datas += collect_data_files("tzdata")

a = Analysis([os.path.join(SPECPATH, "entry.py")], pathex=[root], datas=datas, hiddenimports=collect_submodules("reelagents") + ["tzdata"],
             excludes=["tkinter", "unittest", "pydoc_data"], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="reel-agents", console=True, strip=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="reel-agents")
