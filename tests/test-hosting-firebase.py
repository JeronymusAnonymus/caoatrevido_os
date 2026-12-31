import json, pathlib
repo = pathlib.Path(__file__).resolve().parent.parent
fb = json.loads((repo / "firebase.json").read_text())
rc = json.loads((repo / ".firebaserc").read_text())
targets = [h["target"] for h in fb["hosting"]]
assert targets == ["caoatrevidoos", "caossssss"], targets
for h in fb["hosting"]:
    assert h["public"] == "site"
    assert any(r["source"] == "/app" for r in h["rewrites"])
    assert any(x["source"] == "/app/sw.js" for x in h["headers"])
    assert "firestore.rules" in h["ignore"]
    assert "realtime-database.rules.json" in h["ignore"]
hosting_rc = rc["targets"]["pixelcloudarchive"]["hosting"]
assert hosting_rc == {"caoatrevidoos": ["caoatrevidoos"], "caossssss": ["caossssss"]}
assert rc["projects"]["default"] == "pixelcloudarchive"
guide = (repo / "docs/hosting-firebase.txt").read_text()
for s in ["caoatrevidoos.web.app", "caossssss.web.app", "Authorized domains",
          "pixelcloudarchive.web.app fica INTACTO", "--only hosting:caoatrevidoos,hosting:caossssss"]:
    assert s in guide, s
print("OK hosting caoatrevidoos + caossssss")
