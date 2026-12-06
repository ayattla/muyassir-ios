#!/usr/bin/env python3
"""Fill the App Store listing from store/metadata.json and store/screens/ through the
App Store Connect API. Never submits for review.

env: ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_PATH
store/screens/iphone-*.png -> 6.9" iPhone set, store/screens/ipad-*.png -> 13" iPad set.
"""
import functools, glob, hashlib, json, os, sys, time, urllib.error, urllib.request
import jwt

API = "https://api.appstoreconnect.apple.com"
STORE = os.environ.get("STORE_DIR", "store")
M = json.load(open(f"{STORE}/metadata.json"))
LOC = M.get("locale", "ar-SA")
report = []


def token():
    now = int(time.time())
    return jwt.encode({"iss": os.environ["ASC_ISSUER_ID"], "iat": now, "exp": now + 900,
                       "aud": "appstoreconnect-v1"}, open(os.environ["ASC_KEY_PATH"]).read(),
                      algorithm="ES256", headers={"kid": os.environ["ASC_KEY_ID"]})


class ApiError(Exception):
    pass


def call(method, path, body=None, base=API):
    req = urllib.request.Request(base + path if path.startswith("/") else path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + token(),
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise ApiError(f"{method} {path.split('?')[0]} -> {e.code} {e.read().decode()[:700]}")


def step(name):
    def wrap(fn):
        @functools.wraps(fn)
        def run(*a):
            try:
                out = fn(*a)
                report.append(f"OK   {name}")
                return out
            except Exception as e:  # keep going; report at the end
                report.append(f"FAIL {name}: {e}")
        return run
    return wrap


app = call("GET", f"/v1/apps?filter[bundleId]={M['bundleId']}")["data"]
app = [a for a in app if a["attributes"]["bundleId"] == M["bundleId"]][0]
APP = app["id"]
print("app", APP, app["attributes"]["name"])

infos = call("GET", f"/v1/apps/{APP}/appInfos")["data"]
INFO = next((i for i in infos if i["attributes"].get("appStoreState") != "READY_FOR_SALE"), infos[0])["id"]
vers = call("GET", f"/v1/apps/{APP}/appStoreVersions?filter[platform]=IOS")["data"]
VER = next((v for v in vers if v["attributes"]["appStoreState"] in
           ("PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED")), {"id": None})["id"]


@step("categories")
def categories():
    rel = {"primaryCategory": {"data": {"type": "appCategories", "id": M["primaryCategory"]}}}
    if M.get("secondaryCategory"):
        rel["secondaryCategory"] = {"data": {"type": "appCategories", "id": M["secondaryCategory"]}}
    call("PATCH", f"/v1/appInfos/{INFO}", {"data": {"type": "appInfos", "id": INFO, "relationships": rel}})


@step("name, subtitle, privacy URL")
def info_loc():
    locs = call("GET", f"/v1/appInfos/{INFO}/appInfoLocalizations")["data"]
    attrs = {"name": M["name"], "subtitle": M["subtitle"], "privacyPolicyUrl": M["privacyUrl"]}
    loc = next((l for l in locs if l["attributes"]["locale"] == LOC), None)
    if loc:
        call("PATCH", f"/v1/appInfoLocalizations/{loc['id']}",
             {"data": {"type": "appInfoLocalizations", "id": loc["id"], "attributes": attrs}})
    else:
        attrs["locale"] = LOC
        call("POST", "/v1/appInfoLocalizations", {"data": {"type": "appInfoLocalizations", "attributes": attrs,
             "relationships": {"appInfo": {"data": {"type": "appInfos", "id": INFO}}}}})


def version_loc():
    locs = call("GET", f"/v1/appStoreVersions/{VER}/appStoreVersionLocalizations")["data"]
    return next(l for l in locs if l["attributes"]["locale"] == LOC)["id"]


@step("description, keywords, promo text, URLs")
def ver_loc():
    lid = version_loc()
    attrs = {k: M[k] for k in ("description", "keywords", "promotionalText", "supportUrl", "marketingUrl") if M.get(k)}
    call("PATCH", f"/v1/appStoreVersionLocalizations/{lid}",
         {"data": {"type": "appStoreVersionLocalizations", "id": lid, "attributes": attrs}})


@step("copyright and latest build")
def version():
    b = call("GET", f"/v1/builds?filter[app]={APP}&filter[processingState]=VALID&sort=-uploadedDate&limit=1")["data"]
    body = {"data": {"type": "appStoreVersions", "id": VER, "attributes": {"copyright": M["copyright"]}}}
    if b:
        body["data"]["relationships"] = {"build": {"data": {"type": "builds", "id": b[0]["id"]}}}
        print("build", b[0]["attributes"]["version"])
    else:
        report.append("NOTE no processed build yet")
    call("PATCH", f"/v1/appStoreVersions/{VER}", body)


@step("content rights")
def rights():
    call("PATCH", f"/v1/apps/{APP}", {"data": {"type": "apps", "id": APP,
         "attributes": {"contentRightsDeclaration": M["contentRights"]}}})


@step("age rating 4+")
def age():
    ar = call("GET", f"/v1/appInfos/{INFO}/ageRatingDeclaration")["data"]
    attrs = dict(M["ageRating"])
    for _ in range(30):
        try:
            call("PATCH", f"/v1/ageRatingDeclarations/{ar['id']}",
                 {"data": {"type": "ageRatingDeclarations", "id": ar["id"], "attributes": attrs}})
            return
        except ApiError as e:
            import re
            need = re.findall(r"value for the attribute '(\w+)'", str(e))
            if need:
                for k in need:
                    attrs[k] = False
                continue
            bad = [k for k in attrs if f"/attributes/{k}" in str(e) or f"'{k}'" in str(e) or f'"{k}"' in str(e)]
            if not bad:
                raise
            for k in bad:
                attrs.pop(k)
    raise ApiError("age rating: too many retries")


@step("price free")
def price():
    pts = call("GET", f"/v1/apps/{APP}/appPricePoints?filter[territory]=USA&limit=200")["data"]
    free = next(p for p in pts if float(p["attributes"]["customerPrice"]) == 0)["id"]
    call("POST", "/v1/appPriceSchedules", {"data": {"type": "appPriceSchedules", "relationships": {
        "app": {"data": {"type": "apps", "id": APP}},
        "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
        "manualPrices": {"data": [{"type": "appPrices", "id": "${p0}"}]}}},
        "included": [{"type": "appPrices", "id": "${p0}", "attributes": {"startDate": None},
                      "relationships": {"appPricePoint": {"data": {"type": "appPricePoints", "id": free}}}}]})


@step("available in all countries")
def availability():
    terrs, url = [], "/v1/territories?limit=200"
    while url:
        r = call("GET", url)
        terrs += [t["id"] for t in r["data"]]
        url = r.get("links", {}).get("next")
    call("POST", "/v2/appAvailabilities", {"data": {"type": "appAvailabilities",
        "attributes": {"availableInNewTerritories": True},
        "relationships": {"app": {"data": {"type": "apps", "id": APP}},
                          "territoryAvailabilities": {"data": [{"type": "territoryAvailabilities", "id": f"${{t{i}}}"}
                                                               for i in range(len(terrs))]}}},
        "included": [{"type": "territoryAvailabilities", "id": f"${{t{i}}}", "attributes": {"available": True},
                      "relationships": {"territory": {"data": {"type": "territories", "id": t}}}}
                     for i, t in enumerate(terrs)]})


def upload_set(lid, display, files):
    sets = call("GET", f"/v1/appStoreVersionLocalizations/{lid}/appScreenshotSets")["data"]
    s = next((x for x in sets if x["attributes"]["screenshotDisplayType"] == display), None)
    if not s:
        s = call("POST", "/v1/appScreenshotSets", {"data": {"type": "appScreenshotSets",
            "attributes": {"screenshotDisplayType": display}, "relationships": {
                "appStoreVersionLocalization": {"data": {"type": "appStoreVersionLocalizations", "id": lid}}}}})["data"]
    for old in call("GET", f"/v1/appScreenshotSets/{s['id']}/appScreenshots")["data"]:
        call("DELETE", f"/v1/appScreenshots/{old['id']}")
    for f in files:
        data = open(f, "rb").read()
        shot = call("POST", "/v1/appScreenshots", {"data": {"type": "appScreenshots",
            "attributes": {"fileName": os.path.basename(f), "fileSize": len(data)},
            "relationships": {"appScreenshotSet": {"data": {"type": "appScreenshotSets", "id": s["id"]}}}}})["data"]
        for op in shot["attributes"]["uploadOperations"]:
            part = data[op["offset"]:op["offset"] + op["length"]]
            req = urllib.request.Request(op["url"], method=op["method"], data=part,
                                         headers={h["name"]: h["value"] for h in op["requestHeaders"]})
            urllib.request.urlopen(req).read()
        call("PATCH", f"/v1/appScreenshots/{shot['id']}", {"data": {"type": "appScreenshots", "id": shot["id"],
             "attributes": {"uploaded": True, "sourceFileChecksum": hashlib.md5(data).hexdigest()}}})
        print("uploaded", f)


@step("screenshots")
def screenshots():
    lid = version_loc()
    for prefix, display in (("iphone", "APP_IPHONE_67"), ("ipad", "APP_IPAD_PRO_3GEN_129")):
        files = sorted(glob.glob(f"{STORE}/screens/{prefix}-*.png"))[:10]
        if files:
            upload_set(lid, display, files)


@step("review contact")
def review():
    rv = M.get("review")
    if not rv:
        return
    attrs = {"contactFirstName": rv["first"], "contactLastName": rv["last"], "contactPhone": rv["phone"],
             "contactEmail": rv["email"], "demoAccountRequired": False, "notes": rv.get("notes", "")}
    try:
        cur = call("GET", f"/v1/appStoreVersions/{VER}/appStoreReviewDetail")["data"]
    except ApiError:
        cur = None
    if cur:
        call("PATCH", f"/v1/appStoreReviewDetails/{cur['id']}",
             {"data": {"type": "appStoreReviewDetails", "id": cur["id"], "attributes": attrs}})
    else:
        call("POST", "/v1/appStoreReviewDetails", {"data": {"type": "appStoreReviewDetails", "attributes": attrs,
             "relationships": {"appStoreVersion": {"data": {"type": "appStoreVersions", "id": VER}}}}})


@step("remove China mainland")
def nochina():
    av = call("GET", f"/v1/apps/{APP}/appAvailabilityV2")["data"]
    url = f"/v2/appAvailabilities/{av['id']}/territoryAvailabilities?limit=200&include=territory"
    while url:
        r = call("GET", url)
        for t in r["data"]:
            if t["relationships"]["territory"]["data"]["id"] == "CHN":
                call("PATCH", f"/v1/territoryAvailabilities/{t['id']}", {"data": {"type": "territoryAvailabilities",
                     "id": t["id"], "attributes": {"available": False}}})
                print("CHN off")
                return
        url = r.get("links", {}).get("next")
    raise ApiError("CHN not found")


@step("new version")
def newversion():
    global VER
    want = M.get("nextVersion", "1.1")
    if not VER:
        VER = call("POST", "/v1/appStoreVersions", {"data": {"type": "appStoreVersions",
            "attributes": {"platform": "IOS", "versionString": want},
            "relationships": {"app": {"data": {"type": "apps", "id": APP}}}}})["data"]["id"]
        print("created version", want)
    else:
        call("PATCH", f"/v1/appStoreVersions/{VER}", {"data": {"type": "appStoreVersions", "id": VER, "attributes": {"versionString": want}}})
    if M.get("whatsNew"):
        lid = version_loc()
        call("PATCH", f"/v1/appStoreVersionLocalizations/{lid}", {"data": {"type": "appStoreVersionLocalizations", "id": lid,
             "attributes": {"whatsNew": M["whatsNew"]}}})
    b = call("GET", f"/v1/builds?filter[app]={APP}&filter[processingState]=VALID&sort=-uploadedDate&limit=1")["data"]
    if b:
        call("PATCH", f"/v1/appStoreVersions/{VER}", {"data": {"type": "appStoreVersions", "id": VER,
             "relationships": {"build": {"data": {"type": "builds", "id": b[0]["id"]}}}}})
        print("attached build", b[0]["attributes"]["version"])


def status():
    for v in call("GET", f"/v1/apps/{APP}/appStoreVersions?filter[platform]=IOS&limit=5")["data"]:
        a = v["attributes"]; print("VERSION", a["versionString"], a["appStoreState"])
    for b in call("GET", f"/v1/builds?filter[app]={APP}&sort=-uploadedDate&limit=3")["data"]:
        a = b["attributes"]; print("BUILD", a["version"], a["processingState"], a["uploadedDate"][:16])


only = sys.argv[1:]
if only == ["status"]:
    status(); sys.exit(0)
for fn in (categories, info_loc, ver_loc, version, rights, age, price, availability, screenshots, review, nochina, newversion):
    if (not only and fn is not newversion) or fn.__name__ in only:
        fn()
print("\n".join(report))
sys.exit(1 if any(r.startswith("FAIL") for r in report) else 0)
