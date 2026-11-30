#!/usr/bin/env python3
"""Sign for the App Store through the public App Store Connect API.

xcodebuild's own cloud signing rejects API keys on some runners, so this
creates a short-lived Apple Distribution certificate and App Store profiles,
installs them, and writes the export options. `cleanup` revokes them again.

usage: asc_sign.py setup <team> <bundle-id>...   |   asc_sign.py cleanup
env:   ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_PATH
"""
import base64, json, os, plistlib, subprocess, sys, time, urllib.request, urllib.error
import jwt

API = "https://api.appstoreconnect.apple.com/v1"
STATE = os.path.expanduser("~/asc_sign_state.json")
WORK = os.path.expanduser("~/asc_sign")
KEYCHAIN = os.path.expanduser("~/Library/Keychains/asc-sign.keychain-db")


def token():
    key = open(os.environ["ASC_KEY_PATH"]).read()
    now = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 900,
                       "aud": "appstoreconnect-v1"}, key, algorithm="ES256",
                      headers={"kid": os.environ["ASC_KEY_ID"]})


def api(method, path, body=None):
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": "Bearer " + token(),
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path} -> {e.code}: {e.read().decode()[:600]}")


def sh(*cmd, **kw):
    subprocess.run(cmd, check=True, **kw)


def setup(team, bundles):
    os.makedirs(WORK, exist_ok=True)
    os.chdir(WORK)
    sh("openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "dist.key",
       "-out", "dist.csr", "-subj", "/CN=GitHub Actions/C=SA")
    csr = open("dist.csr").read()
    cert = api("POST", "/certificates", {"data": {"type": "certificates", "attributes": {
        "certificateType": "DISTRIBUTION", "csrContent": csr}}})["data"]
    state = {"cert": cert["id"], "profiles": []}
    json.dump(state, open(STATE, "w"))
    open("dist.cer", "wb").write(base64.b64decode(cert["attributes"]["certificateContent"]))
    sh("openssl", "x509", "-inform", "DER", "-in", "dist.cer", "-out", "dist.pem")
    pw = "asc"
    p12 = ["openssl", "pkcs12", "-export", "-inkey", "dist.key", "-in", "dist.pem",
           "-out", "dist.p12", "-passout", "pass:" + pw]
    if subprocess.run(p12 + ["-legacy"]).returncode:
        sh(*p12)
    sh("security", "create-keychain", "-p", pw, KEYCHAIN)
    sh("security", "set-keychain-settings", "-lut", "21600", KEYCHAIN)
    sh("security", "unlock-keychain", "-p", pw, KEYCHAIN)
    sh("security", "import", "dist.p12", "-k", KEYCHAIN, "-P", pw, "-T", "/usr/bin/codesign",
       "-T", "/usr/bin/security")
    sh("security", "set-key-partition-list", "-S", "apple-tool:,apple:,codesign:", "-s",
       "-k", pw, KEYCHAIN, stdout=subprocess.DEVNULL)
    lst = subprocess.run(["security", "list-keychains", "-d", "user"], capture_output=True,
                         text=True).stdout.split()
    sh("security", "list-keychains", "-d", "user", "-s", KEYCHAIN, *[k.strip('"') for k in lst])

    dirs = [os.path.expanduser("~/Library/MobileDevice/Provisioning Profiles"),
            os.path.expanduser("~/Library/Developer/Xcode/UserData/Provisioning Profiles")]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
    mapping = {}
    for b in bundles:
        found = api("GET", f"/bundleIds?filter[identifier]={b}&limit=5")["data"]
        found = [x for x in found if x["attributes"]["identifier"] == b]
        if found:
            bid = found[0]["id"]
        else:
            bid = api("POST", "/bundleIds", {"data": {"type": "bundleIds", "attributes": {
                "identifier": b, "name": b.replace(".", " "), "platform": "IOS"}}})["data"]["id"]
        name = f"GH {b} {int(time.time())}"
        prof = api("POST", "/profiles", {"data": {"type": "profiles",
            "attributes": {"name": name, "profileType": "IOS_APP_STORE"},
            "relationships": {"bundleId": {"data": {"type": "bundleIds", "id": bid}},
                              "certificates": {"data": [{"type": "certificates", "id": cert["id"]}]}}}})["data"]
        state["profiles"].append(prof["id"])
        json.dump(state, open(STATE, "w"))
        content = base64.b64decode(prof["attributes"]["profileContent"])
        for d in dirs:
            open(os.path.join(d, prof["attributes"]["uuid"] + ".mobileprovision"), "wb").write(content)
        mapping[b] = name
        print("profile", b, "->", name)

    opts = {"method": "app-store-connect", "signingStyle": "manual", "teamID": team,
            "signingCertificate": "Apple Distribution", "provisioningProfiles": mapping,
            "uploadSymbols": True, "manageAppVersionAndBuildNumber": False}
    plistlib.dump(opts, open(os.path.expanduser("~/ExportOptions.plist"), "wb"))
    print("export options written")


def cleanup():
    if not os.path.exists(STATE):
        return
    st = json.load(open(STATE))
    for p in st["profiles"]:
        try:
            api("DELETE", f"/profiles/{p}")
        except SystemExit as e:
            print(e)
    try:
        api("DELETE", f"/certificates/{st['cert']}")
    except SystemExit as e:
        print(e)
    subprocess.run(["security", "delete-keychain", KEYCHAIN])
    print("revoked")


if __name__ == "__main__":
    if sys.argv[1] == "setup":
        setup(sys.argv[2], sys.argv[3:])
    else:
        cleanup()
