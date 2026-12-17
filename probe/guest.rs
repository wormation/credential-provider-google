use serde_json::{Value, json};
use wormation_plugin_sdk::guest_v3::{self as api, *};

struct Probe;
impl api::exports::wormation::node::node::Guest for Probe {
    fn descriptors() -> Vec<Descriptor> {
        vec![Descriptor {
            kind: "probe.read".into(),
            display_name: "Consent probe".into(),
            description: "Test a single approved route".into(),
            category: "Examples".into(),
            icon: "file".into(),
            inputs: vec!["main".into()],
            outputs: vec!["main".into()],
            dynamic_outputs: false,
            automatic_retry: false,
            requires: vec![Capability::Http],
            config_schema: json!({"fields":[{"name":"action","label":"Action","type":"string","runtimeExpression":false}]}).to_string(),
        }]
    }

    fn output_ports(_: String, _: String) -> Vec<String> {
        vec!["main".into()]
    }

    fn execute(_: String, ctx: Context) -> Result<NodeResult, NodeError> {
        let config: Value = serde_json::from_str(&ctx.config).unwrap();
        assert!(config.get("credential").is_none());
        let (method, url) = match config["action"].as_str().unwrap() {
            "read" => (
                "GET",
                "https://www.googleapis.com/calendar/v3/calendars/primary/events",
            ),
            "write" => (
                "POST",
                "https://www.googleapis.com/calendar/v3/calendars/primary/events",
            ),
            "drive" => ("POST", "https://www.googleapis.com/upload/drive/v3/files"),
            _ => return Err(NodeError::Config("Unknown probe action".into())),
        };
        let reply = host::http_fetch(&host::HttpRequest {
            method: method.into(),
            url: url.into(),
            headers: vec![],
            body: None,
            timeout_ms: 5000,
            max_response_bytes: 4096,
        })
        .map_err(NodeError::Execution)?;
        Ok(NodeResult::Output(vec![Outcome::Item(OutputItem {
            origin: Some(Source {
                port: "main".into(),
                index: 0,
            }),
            port: "main".into(),
            item: json!({"status":reply.status}).to_string(),
        })]))
    }
}
api::export_v3!(Probe with_types_in api);
