"""Verify the installed provider and two consumer pins using isolated transport."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
import tomllib

AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com"
ORIGIN = "https://www.googleapis.com"
SCOPE = ORIGIN + "/auth/calendar.events.readonly"
SECRET = "fixture-secret"


def check(args):
    oauth = consent.OAuth(TOKEN)
    calls = []

    def respond(method, path, headers, raw):
        if path == "/token":
            return oauth.exchange(method, path, headers, raw)
        calls.append(headers["Authorization"])
        assert method == "GET" and headers["x-fixture-origin"] == ORIGIN
        assert path.split("?")[0] == "/calendar/v3/calendars/primary/events"
        return 200, {"items": []}

    with api.tenant(respond) as call:
        native = call("CredentialService/CreateCredential", name="Native", type="oauth2AuthorizationCode",
                      presetId="google-calendar", fields=dict(origin=ORIGIN, authorizationUrl=AUTH,
                      tokenUrl=TOKEN+"/token", clientId="fixture", clientSecret=SECRET, scope=SCOPE))["credential"]["id"]
        oauth.authorize(call, native, "native", AUTH, SCOPE)
        p = api.install(call, args.bundle, "wormation/credential-provider-google" if args.marketplace else None)
        assert p["credentialProvider"] and not p.get("kinds")
        pin = tomllib.loads(Path("probe/manifest.toml").read_text())["requires_provider"]
        assert p["providerPin"] == pin and len(p["credentialRequests"]) == 8
        kind, = [r["id"] for r in p["credentialRequests"] if SCOPE + ")" in r["strategy"]]
        hosts = ["www.googleapis.com", "accounts.google.com", "oauth2.googleapis.com"]
        consent.activate(call, p, [kind], hosts=hosts)

        def account(name):
            return call("CredentialService/CreateCredential", name=name, type=kind,
                        fields=dict(client_id="fixture", client_secret=SECRET))["credential"]["id"]

        first, second = account("First"), account("Second")
        oauth.authorize(call, first, "first", AUTH, SCOPE, expires=1)
        oauth.authorize(call, second, "bad", AUTH, SCOPE, granted=ORIGIN+"/auth/drive.file")
        oauth.authorize(call, second, "second", AUTH, SCOPE)
        print("Provider-only consent, PKCE and mismatched scope rejection passed")
        probe = Path("target/probe.wormation-plugin")
        old = api.install(call, probe)
        data = json.loads(probe.read_bytes())
        data["manifest"]["version"] = "0.1.1"
        newer = call("PluginService/UploadPlugin", manifestJson=json.dumps(data["manifest"]),
                     component=data["component"])["plugin"]

        def remove(plugin):
            call("PluginService/DeletePlugin", package=plugin["package"], version=plugin["version"],
                 installation=plugin["installation"], acknowledgeHistory=True)

        try:
            remove(p)
        except RuntimeError as err:
            assert "failed_precondition" in str(err) and "still in use" in str(err), err
        else:
            raise AssertionError("Referenced provider removed")

        def run(plugin, action="read", who=first, success=True):
            before = len(calls)
            try:
                result = api.run(call, plugin["kinds"][0], dict(credential=who, action=action), [{}])
            except RuntimeError as err:
                assert not success and "credential" in str(err).lower(), err
            else:
                assert (result["status"] == "succeeded") == success, result.get("error")
                assert SECRET not in json.dumps(result) and "refresh-" not in json.dumps(result)
                if success:
                    assert json.loads(result["itemsJson"]) == [{"status": 200}]
            if not success:
                assert len(calls) == before

        for plugin in [old, newer]:
            assert plugin["providerPin"] == pin
            recipe, = plugin["credentialRequests"]
            assert SCOPE in recipe["strategy"]
            consent.activate(call, plugin, [recipe["id"]], enabled=True, hosts=hosts)
            run(plugin, success=False)
            consent.link(call, plugin, first, hosts=hosts)
            run(plugin, who=second, success=False)
            if plugin is old:
                with ThreadPoolExecutor(max_workers=2) as pool:
                    list(pool.map(run, [old, old]))
                assert oauth.refreshes == ["refresh-first"]
                assert calls == ["Bearer renewed-refresh-first"] * 2
            run(plugin, "drive", success=False)
            run(plugin, "write", success=False)
            run(plugin)
        remove(newer)
        run(old)
        print("Concurrent refresh, service and account isolation, rollback passed")
        oauth.authorize(call, first, "revoked", AUTH, SCOPE, expires=1)
        oauth.revoked.add("refresh-revoked")
        run(old, success=False)
        assert oauth.refreshes[-1] == "refresh-revoked"
        remove(old)
        accounts = call("CredentialService/ListCredentials")["credentials"]
        assert {first, second, native} <= {a["id"] for a in accounts}
        assert SECRET not in json.dumps(accounts)
        result = api.run(call, "integration.googleCalendar", dict(credential=native, calendarId="primary",
                         timeMin="2026-01-01T00:00:00Z", timeMax="2026-01-02T00:00:00Z"), [{}])
        assert result["status"] == "succeeded" and calls[-1] == "Bearer access-native"
        other = call("TeamService/CreateTenant", name="Second", slug="second")["tenantId"]
        call("TeamService/SwitchTenant", tenantId=other)
        assert not call("CredentialService/ListCredentials").get("credentials")
        try:
            call("CredentialService/BeginOAuth", id=first)
        except RuntimeError as err:
            assert "not_found" in str(err).lower() or "not found" in str(err).lower(), err
        else:
            raise AssertionError("foreign account available")
        print("Revocation, removal, native compatibility and tenant isolation passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wormation", type=Path, default=Path("../../wormation"))
    parser.add_argument("--bundle", type=Path, default=Path("google.wormation-plugin"))
    parser.add_argument("--marketplace", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.wormation.resolve() / "crates/plugin-host/fixtures"))
    import integration as api
    import consent
    check(args)
