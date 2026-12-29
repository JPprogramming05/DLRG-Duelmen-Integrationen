//! Stateless evaluation. HA owns snapshots, event delivery and the unchanged v1 archive.
use caseless::Caseless;
use chrono::{DateTime, Datelike, NaiveDateTime, TimeZone, Timelike, Utc};
use chrono_tz::Tz;
use regex::Regex;
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};
use unicode_normalization::UnicodeNormalization;

pub const PROTOCOL: u32 = 1;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Request {
    pub protocol: u32,
    pub operation: String,
    pub payload: Value,
}

#[derive(Serialize)]
pub struct Response {
    pub protocol: u32,
    pub version: &'static str,
    pub result: Value,
}

pub fn evaluate(request: Request) -> Result<Response, &'static str> {
    if request.protocol != PROTOCOL {
        return Err("protocol_mismatch");
    }
    let result = match request.operation.as_str() {
        "alarms" => alarms(request.payload),
        "statistics" => statistics(request.payload, true),
        "report" => statistics(request.payload, false),
        "export" => export(request.payload),
        _ => Err("unknown_operation"),
    }?;
    Ok(Response {
        protocol: PROTOCOL,
        version: env!("CARGO_PKG_VERSION"),
        result,
    })
}

fn timestamp(value: &Value) -> Option<DateTime<Utc>> {
    if let Some(text) = value.as_str() {
        if let Ok(date) = DateTime::parse_from_rfc3339(text) {
            return Some(date.with_timezone(&Utc));
        }
        if let Ok(date) = NaiveDateTime::parse_from_str(text, "%Y-%m-%dT%H:%M:%S%.f") {
            return Some(Utc.from_utc_datetime(&date));
        }
    }
    let number = value.as_f64().or_else(|| value.as_str()?.parse().ok())?;
    if !number.is_finite() || number.abs() > 8_000_000_000_000.0 {
        return None;
    }
    DateTime::from_timestamp_micros((number * 1_000_000.0).round() as i64)
}

#[derive(Deserialize)]
struct AlarmInput {
    incidents: Vec<Value>,
    source_status: BTreeMap<String, Value>,
    previous: Vec<Value>,
    unprimed: BTreeSet<String>,
    started: bool,
}

fn alarms(payload: Value) -> Result<Value, &'static str> {
    let mut input: AlarmInput = serde_json::from_value(payload).map_err(|_| "invalid_alarms")?;
    for alarm in input.incidents.iter().chain(input.previous.iter()) {
        if !alarm["id"].is_string()
            || !alarm["entry_id"].is_string()
            || !alarm["stale"].is_boolean()
        {
            return Err("invalid_incident");
        }
    }
    input.incidents.sort_by(|a, b| {
        timestamp(&b["started_at"])
            .cmp(&timestamp(&a["started_at"]))
            .then_with(|| b["id"].as_str().cmp(&a["id"].as_str()))
    });
    let all_available = !input.source_status.is_empty()
        && input.source_status.values().all(|s| s["available"] == true);
    let any_available = input.source_status.values().any(|s| s["available"] == true);
    let status = if all_available {
        if input.incidents.is_empty() {
            "idle"
        } else {
            "active"
        }
    } else if any_available {
        "partial"
    } else {
        "unavailable"
    };
    let mut events = Vec::new();
    if input.started {
        let previous: BTreeMap<_, _> = input
            .previous
            .iter()
            .map(|a| (a["id"].as_str(), a))
            .collect();
        // Match Python dict semantics: one identity, last account view, first insertion order.
        let mut current: BTreeMap<_, _> = input
            .incidents
            .iter()
            .map(|a| (a["id"].as_str(), a))
            .collect();
        let unique: Vec<_> = input
            .incidents
            .iter()
            .filter_map(|a| current.remove(&a["id"].as_str()))
            .collect();
        let fresh: Vec<_> = unique
            .iter()
            .copied()
            .filter(|a| {
                !previous.contains_key(&a["id"].as_str())
                    && a["stale"] == false
                    && !input
                        .unprimed
                        .contains(a["entry_id"].as_str().unwrap_or_default())
            })
            .collect();
        for alarm in &fresh {
            events.push(json!({"type": "alarm_received", "incident": alarm}));
        }
        for alarm in &unique {
            if let Some(old) = previous.get(&alarm["id"].as_str())
                && alarm["stale"] == false
                && ["keyword", "message", "address", "latitude", "longitude"]
                    .iter()
                    .any(|field| old[*field] != alarm[*field])
            {
                events.push(json!({"type": "alarm_updated", "incident": alarm}));
            }
        }
        if previous.is_empty()
            && let Some(first) = fresh.first()
        {
            events.push(json!({"type": "alarm_active", "incident": first}));
        }
        if !previous.is_empty() && input.incidents.is_empty() && all_available {
            events.push(json!({"type": "alarms_cleared", "incident": null}));
        }
    }
    Ok(json!({"data": {
        "incidents": input.incidents, "source_status": input.source_status,
        "all_available": all_available, "status": status, "alarm_display": true
    }, "events": events}))
}

#[derive(Clone, Deserialize, Serialize, PartialEq)]
struct Record {
    at: String,
    provider: String,
    source_key: String,
    #[serde(default)]
    probe_terms: Vec<String>,
    #[serde(default = "other")]
    category: String,
}

fn other() -> String {
    "Sonstiges".into()
}

#[derive(Deserialize, Serialize)]
struct Archive {
    records: BTreeMap<String, Record>,
    bindings: BTreeMap<String, Vec<String>>,
    created_at: String,
}

#[derive(Deserialize)]
struct StatsInput {
    archive: Archive,
    #[serde(default)]
    items: Vec<Value>,
    selected_keys: BTreeSet<String>,
    probe_terms: Vec<String>,
    rules: Vec<(String, Vec<String>)>,
    exclude_probes: bool,
    year: i32,
    now: DateTime<Utc>,
    zone: Tz,
    entry_id: String,
    source_status: Value,
    #[serde(default)]
    invalid_ids: BTreeSet<String>,
}

fn fold(value: &str) -> String {
    value
        .nfkc()
        .default_case_fold()
        .collect::<String>()
        .replace('ä', "ae")
        .replace('ö', "oe")
        .replace('ü', "ue")
}

fn term_regex(term: &str) -> Result<Regex, regex::Error> {
    // Rust regex has no lookarounds. The surrounding captures have Python's Unicode word meaning.
    Regex::new(&format!(
        r"(?:^|[^\p{{L}}\p{{N}}_]){}(?:$|[^\p{{L}}\p{{N}}_])",
        regex::escape(&fold(term))
    ))
}

#[cfg(test)]
fn matches(text: &str, term: &str) -> bool {
    term_regex(term).is_ok_and(|pattern| pattern.is_match(&fold(text)))
}

fn read_stats(payload: Value) -> Result<StatsInput, &'static str> {
    let input: StatsInput = serde_json::from_value(payload).map_err(|_| "invalid_statistics")?;
    if !(1970..=9999).contains(&input.year)
        || input.rules.len() > 30
        || input
            .archive
            .records
            .values()
            .any(|r| r.provider != "groupalarm" && r.provider != "divera")
    {
        return Err("invalid_statistics");
    }
    Ok(input)
}

fn statistics(payload: Value, ingest: bool) -> Result<Value, &'static str> {
    let mut input = read_stats(payload)?;
    let mut changed = false;
    if ingest {
        let probes: Vec<_> = input
            .probe_terms
            .iter()
            .map(|term| term_regex(term).map(|regex| (term, regex)))
            .collect::<Result<_, _>>()
            .map_err(|_| "invalid_terms")?;
        let rules: Vec<_> = input
            .rules
            .iter()
            .map(|(label, terms)| {
                terms
                    .iter()
                    .map(|term| term_regex(term))
                    .collect::<Result<Vec<_>, _>>()
                    .map(|regexes| (label, regexes))
            })
            .collect::<Result<_, _>>()
            .map_err(|_| "invalid_rules")?;
        for item in &input.items {
            let id = item["id"].as_str().ok_or("invalid_record")?;
            let Some(at) = timestamp(&item["at"]) else {
                input.invalid_ids.insert(id.into());
                continue;
            };
            if at.timestamp() <= 0 || at > input.now + chrono::Duration::days(1) {
                input.invalid_ids.insert(id.into());
                continue;
            }
            let provider = item["provider"].as_str().ok_or("invalid_provider")?;
            if provider != "groupalarm" && provider != "divera" {
                return Err("invalid_provider");
            }
            let keyword = item["keyword"].as_str().unwrap_or_default();
            let folded = fold(keyword);
            let mut record = Record {
                at: at.to_rfc3339_opts(
                    if at.timestamp_subsec_micros() == 0 {
                        chrono::SecondsFormat::Secs
                    } else {
                        chrono::SecondsFormat::Micros
                    },
                    false,
                ),
                provider: provider.into(),
                source_key: item["source_key"].as_str().ok_or("invalid_source")?.into(),
                probe_terms: probes
                    .iter()
                    .filter(|(_, pattern)| pattern.is_match(&folded))
                    .map(|(term, _)| (*term).clone())
                    .collect(),
                category: rules
                    .iter()
                    .find(|(_, patterns)| patterns.iter().any(|pattern| pattern.is_match(&folded)))
                    .map(|(label, _)| (*label).clone())
                    .unwrap_or_else(other),
            };
            if keyword.is_empty()
                && let Some(old) = input.archive.records.get(id)
            {
                record.probe_terms = old.probe_terms.clone();
                record.category = old.category.clone();
            }
            if input.archive.records.get(id) != Some(&record) {
                input.archive.records.insert(id.into(), record);
                changed = true;
            }
        }
    }
    let report = report(&input);
    Ok(json!({"archive": input.archive, "report": report,
        "changed": changed, "invalid_ids": input.invalid_ids}))
}

fn report(input: &StatsInput) -> Value {
    let now = input.now.with_timezone(&input.zone);
    let mut years = BTreeSet::from([now.year()]);
    if let Some(created) = timestamp(&json!(input.archive.created_at)) {
        years.insert(created.with_timezone(&input.zone).year());
    }
    let mut months = [0_u64; 12];
    let mut weekdays = [0_u64; 7];
    let mut hours = [0_u64; 24];
    let mut providers =
        BTreeMap::from([("groupalarm".to_string(), 0_u64), ("divera".to_string(), 0)]);
    let mut categories = BTreeMap::<String, u64>::new();
    let (mut total, mut today, mut month, mut excluded_count) = (0_u64, 0_u64, 0_u64, 0_u64);
    let mut dates = BTreeSet::new();
    for record in input.archive.records.values() {
        if !input.selected_keys.contains(&record.source_key) {
            continue;
        }
        let Some(at) = timestamp(&json!(record.at)) else {
            continue;
        };
        let local = at.with_timezone(&input.zone);
        years.insert(local.year());
        if local.year() != input.year {
            continue;
        }
        dates.insert(local.date_naive().to_string());
        if input.exclude_probes && !record.probe_terms.is_empty() {
            excluded_count += 1;
            continue;
        }
        total += 1;
        today += u64::from(local.date_naive() == now.date_naive());
        month += u64::from(local.year() == now.year() && local.month() == now.month());
        if let Some(count) = months.get_mut(local.month0() as usize) {
            *count += 1;
        }
        if let Some(count) = weekdays.get_mut(local.weekday().num_days_from_monday() as usize) {
            *count += 1;
        }
        if let Some(count) = hours.get_mut(local.hour() as usize) {
            *count += 1;
        }
        *providers.entry(record.provider.clone()).or_default() += 1;
        *categories.entry(record.category.clone()).or_default() += 1;
    }
    let first = years.first().copied().unwrap_or(now.year());
    let last = years.last().copied().unwrap_or(now.year());
    let years: Vec<_> = (first..=last).rev().collect();
    json!({
        "statistics": true, "profile_entry_id": input.entry_id, "year": input.year, "years": years,
        "period_start": format!("{:04}-01-01", input.year), "period_end": format!("{:04}-12-31", input.year),
        "total": total, "today": today, "month": month, "months": months, "weekdays": weekdays,
        "hours": hours, "providers": providers, "categories": categories, "excluded_probes": excluded_count,
        "exclude_probes": input.exclude_probes, "created_at": input.archive.created_at,
        "earliest_available": dates.first(), "latest_available": dates.last(), "history_complete": false,
        "source_status": input.source_status, "invalid_timestamp_count": input.invalid_ids.len()
    })
}

fn csv_cell(value: &str) -> String {
    if value.contains([';', '"', '\n', '\r']) {
        format!("\"{}\"", value.replace('"', "\"\""))
    } else {
        value.into()
    }
}

fn export(payload: Value) -> Result<Value, &'static str> {
    let input = read_stats(payload)?;
    let mut rows = BTreeMap::<(String, String, String), u64>::new();
    for record in input.archive.records.values() {
        if !input.selected_keys.contains(&record.source_key)
            || (input.exclude_probes && !record.probe_terms.is_empty())
        {
            continue;
        }
        let Some(at) = timestamp(&json!(record.at)) else {
            continue;
        };
        let local = at.with_timezone(&input.zone);
        if local.year() == input.year {
            *rows
                .entry((
                    local.date_naive().to_string(),
                    record.provider.clone(),
                    record.category.clone(),
                ))
                .or_default() += 1;
        }
    }
    let mut content = String::from("Datum;Quelle;Kategorie;Alarmierungen\r\n");
    for ((day, provider, category), count) in rows {
        let category = if category.trim_start().starts_with(['=', '+', '-', '@']) {
            format!("'{category}")
        } else {
            category
        };
        content.push_str(&format!(
            "{};{};{};{}\r\n",
            csv_cell(&day),
            csv_cell(&provider),
            csv_cell(&category),
            count
        ));
    }
    Ok(json!({"content": content}))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn alarm_input() -> Value {
        json!({"incidents": [], "previous": [], "source_status": {"a": {"available": true}},
            "unprimed": [], "started": false})
    }

    fn incident(id: &str) -> Value {
        json!({"id": id, "entry_id": "a", "stale": false, "started_at": "2026-12-25T10:00:00Z", "keyword": "TH"})
    }

    #[test]
    fn startup_is_silent_and_new_alarm_has_two_events() {
        let mut input = alarm_input();
        input["incidents"] = json!([incident("1")]);
        assert_eq!(alarms(input.clone()).unwrap()["events"], json!([]));
        input["started"] = json!(true);
        let result = alarms(input).unwrap();
        assert_eq!(result["events"][0]["type"], "alarm_received");
        assert_eq!(result["events"][1]["type"], "alarm_active");
    }

    #[test]
    fn missing_source_never_clears_and_initial_source_is_silent() {
        let mut input = alarm_input();
        input["started"] = json!(true);
        input["previous"] = json!([incident("1")]);
        input["source_status"]["a"]["available"] = json!(false);
        assert_eq!(alarms(input.clone()).unwrap()["events"], json!([]));
        input["incidents"] = json!([incident("2")]);
        input["unprimed"] = json!(["a"]);
        assert_eq!(alarms(input).unwrap()["events"], json!([]));
    }

    #[test]
    fn timestamp_sort_and_unicode_boundaries() {
        assert!(matches("ÜBUNG / Funkprobe", "funkprobe"));
        assert!(matches("Straße", "strasse"));
        assert!(matches("ᾀ", "ἀι"));
        assert!(!matches("Probenentnahme", "probe"));
        assert!(matches("TH-Wasser", "th"));
        assert_eq!(
            timestamp(&json!(1798192800)),
            timestamp(&json!("2026-12-25T10:00:00Z"))
        );
    }

    #[test]
    fn duplicate_account_views_emit_only_one_new_alarm() {
        let mut input = alarm_input();
        input["started"] = json!(true);
        input["incidents"] = json!([incident("same"), incident("same")]);
        let result = alarms(input).unwrap();
        assert_eq!(result["events"].as_array().unwrap().len(), 2);
        assert_eq!(result["events"][0]["type"], "alarm_received");
        assert_eq!(result["events"][1]["type"], "alarm_active");
    }

    #[test]
    fn archives_are_idempotent_and_use_local_year() {
        let mut payload = json!({"archive": {"records": {}, "bindings": {}, "created_at": "2026-12-25T12:00:00Z"},
            "items": [{"id": "1", "provider": "divera", "source_key": "divera:7", "at": "2026-12-31T23:30:00Z", "keyword": "TH"}],
            "selected_keys": ["divera:7"], "probe_terms": ["probe"], "rules": [["Technik", ["th"]]],
            "exclude_probes": true, "year": 2027, "now": "2027-01-02T00:00:00Z", "zone": "Europe/Berlin",
            "entry_id": "stats", "source_status": {}, "invalid_ids": []});
        let first = statistics(payload.clone(), true).unwrap();
        assert_eq!(first["report"]["total"], 1);
        assert_eq!(first["report"]["months"][0], 1);
        payload["archive"] = first["archive"].clone();
        assert_eq!(statistics(payload.clone(), true).unwrap()["changed"], false);
        payload["archive"]["records"]["1"]["category"] = json!("=SUM(1)");
        assert!(
            export(payload).unwrap()["content"]
                .as_str()
                .unwrap()
                .contains("'=SUM(1)")
        );
    }
}
