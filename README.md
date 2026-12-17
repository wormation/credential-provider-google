# Google credentials for Wormation

Install `google` from the Marketplace before its consumers. Use Wormation
v0.32.0 or later with protocol 0.3 activated on all workers. Verify the
downloaded `.wormation-plugin` against the SHA-256 on the GitHub release.
The package has no executable component and stays disabled.

## Connect an account

1. Enable the relevant API in Google Cloud, configure the consent screen,
   and register the exact redirect URI shown in Wormation's Credentials
   screen on a web application OAuth client.
2. Approve `accounts.google.com`, `oauth2.googleapis.com`, the API host
   below and only the credential types needed. Create a provider credential
   with the client ID and secret. Select **Authorize** and confirm the
   intended Google account and scope. Each row requests one scope under
   `https://www.googleapis.com/auth/`.
3. Install the pinned consumer. Approve its type and hosts separately.
   In **Manage capabilities → Reuse existing credentials**, link the
   specific account to that version. Repeat for each consumer version.
   Native credentials stay separate. Use fresh consent for a new binding.

| Type | Scope | API host | Allowed method and route prefix |
|---|---|---|---|
| `youtube` | `youtube.readonly` | youtube.googleapis.com | GET `/youtube/v3/videos` |
| `calendar_read` | `calendar.events.readonly` | www.googleapis.com | GET `/calendar/v3/calendars` |
| `calendar` | `calendar.events` | www.googleapis.com | GET, POST, PATCH `/calendar/v3/calendars` |
| `drive` | `drive.file` | www.googleapis.com | POST `/upload/drive/v3/files` |
| `sheets_read` | `spreadsheets.readonly` | sheets.googleapis.com | GET `/v4/spreadsheets` |
| `sheets` | `spreadsheets` | sheets.googleapis.com | GET, POST `/v4/spreadsheets` |
| `gmail_read` | `gmail.readonly` | gmail.googleapis.com | GET `/gmail/v1/users/me/messages` |
| `gmail_send` | `gmail.send` | gmail.googleapis.com | POST `/gmail/v1/users/me/messages/send` |

Wormation manages PKCE, token exchange and refresh. Reauthorize after
revocation. A missing or mismatched initial scope fails consent. To roll
back, restore the previous flow and approved consumer pin. Keep dependencies
for pending runs. Removing a consumer preserves provider accounts. Remove
dependent consumers and accounts before removing the provider.

## Consumer builds

Copy `manifest.toml` to the consumer as `provider.toml`, bind only the
required types and set:

```toml
requires_provider = "google@0.1.0#06a817e1e7bdbba2ab484c5ee389d51906f2abe294363b12bae87d37c098fa39"
```

## Verification

Use Python 3.11+, Rust with `wasm32-unknown-unknown`, wasm-tools and the
matching core checkout. Build the debug server and run
`python3 crates/plugin-host/fixtures/mock_worker.py` from core. From here:

```sh
python3 generate.py
cli=../../wormation/target/debug/wormation-server
"$cli" plugin pack --manifest manifest.toml --output google.wormation-plugin
cargo build --locked --manifest-path probe/Cargo.toml --target-dir target --release --target wasm32-unknown-unknown
wasm-tools component new target/wasm32-unknown-unknown/release/google_probe.wasm -o target/probe.wasm
"$cli" plugin pack --manifest probe/manifest.toml --provider-manifest manifest.toml --component target/probe.wasm --output target/probe.wormation-plugin
python3 -B verify.py
```

The probe is test-only. It uses a disposable database, synthetic consent
callbacks and loopback HTTP. Pass `--marketplace --bundle PATH` to check a
downloaded release against its Marketplace preview.
