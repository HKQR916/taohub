"""Guard the native capability boundary; the website needs no device permissions."""
import pathlib
import xml.etree.ElementTree as ET

root = pathlib.Path(__file__).resolve().parents[1]
manifest = ET.parse(root / "AndroidManifest.xml").getroot()
android = "{http://schemas.android.com/apk/res/android}"
assert [p.get(android + "name") for p in manifest.findall("uses-permission")] == ["android.permission.INTERNET"]
app = manifest.find("application")
assert app.get(android + "allowBackup") == "false"
assert app.get(android + "hardwareAccelerated") == "true"
assert len(app.findall("activity")) == 3
for protected in app.findall("activity")[1:]:
    assert protected.get(android + "exported") == "false"
    assert not protected.findall("intent-filter")
lab = app.findall("activity")[1]
assert lab.get(android + "exported") == "false"
assert not lab.findall("intent-filter")
source = (root / "src/com/taohub/client/MainActivity.java").read_text()
assert "addJavascriptInterface" not in source
assert "handler.proceed()" not in source  # Never ignore certificate failures.
features = {e.get(android + "name"): e.get(android + "required") for e in manifest.findall("uses-feature")}
assert features == {"android.software.leanback": "false", "android.hardware.touchscreen": "false"}
assert app.get(android + "banner") == "@drawable/tv_banner"
activity = app.find("activity")
assert {e.get(android + "name") for e in activity.findall("intent-filter/category")} == {"android.intent.category.LAUNCHER", "android.intent.category.LEANBACK_LAUNCHER"}
assert all(x in activity.get(android + "configChanges").split("|") for x in ("keyboard", "navigation"))
assert "UrlPolicy.sameOrigin(entry, UrlPolicy.parse(url))" in source
print("Manifest / native capability boundary: passed")
