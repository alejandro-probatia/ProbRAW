//! Parse the command grammar exported at build time before handing arguments
//! to a native unit. Keep the original arguments for any reference fallback.
mod reports;
pub(crate) use reports::{check_outputs, disjoint, location};

use crate::cli::{COMMANDS, lines};
use core_rs::port::quoted;
use serde_json::Value;
use std::{collections::HashSet, ffi::OsString, process::ExitCode, sync::OnceLock};

// The build-time reference supplies the decimal blocks for its Unicode
// version. A numeric character such as a fraction is not a decimal digit.
fn digit(grammar: &Value, c: char) -> Option<char> {
    if c.is_ascii() {
        return c.is_ascii_digit().then_some(c);
    }
    let blocks = grammar["decimal_zeros"].as_array()?;
    let cp = u64::from(c);
    let index = blocks.partition_point(|zero| zero.as_u64().unwrap() <= cp);
    let zero = blocks[index.checked_sub(1)?].as_u64()?;
    char::from_digit((cp - zero) as u32, 10)
}

fn option(grammar: &Value, def: &Value, s: &str) -> bool {
    let Some(rest) = s.strip_prefix('-') else {
        return false;
    };
    if rest.is_empty() {
        return false;
    }
    // argparse resolves an exact option or a unique prefix before treating
    // an unknown token containing spaces as a positional filename. This
    // applies both when consuming a token and when looking ahead for a value.
    if rest.contains(' ') {
        if s.starts_with("-h") {
            return true;
        }
        let Some((flag, _)) = s.split_once('=') else {
            return false;
        };
        return flag.starts_with("--")
            && ("--help".starts_with(flag)
                || def["actions"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .filter_map(|a| a["name"].as_str())
                    .any(|name| name.starts_with(flag)));
    }
    // argparse accepts negative decimal literals as values, but interprets
    // "-1e2", "-1." and "-1,2" as options when passed as separate tokens.
    let digits = |v: &str| v.chars().all(|c| digit(grammar, c).is_some());
    !digits(rest)
        && !rest
            .split_once('.')
            .is_some_and(|(x, y)| digits(x) && !y.is_empty() && digits(y))
}

fn number(grammar: &Value, text: &str) -> Option<String> {
    let s: String = text
        .trim()
        .chars()
        .map(|c| digit(grammar, c).unwrap_or(c))
        .collect();
    let b = s.as_bytes();
    if b.iter().enumerate().any(|(i, &c)| {
        c == b'_'
            && (i == 0
                || !b[i - 1].is_ascii_digit()
                || !b.get(i + 1).is_some_and(u8::is_ascii_digit))
    }) {
        return None;
    }
    Some(s.replace('_', ""))
}

fn command_grammar() -> Option<&'static Value> {
    static GRAMMAR: OnceLock<Option<Value>> = OnceLock::new();
    let grammar = GRAMMAR.get_or_init(|| {
        serde_json::from_str(include_str!(concat!(env!("OUT_DIR"), "/cli.json"))).ok()
    });
    grammar.as_ref()
}

fn integer(grammar: &Value, raw: &str) -> Option<String> {
    let value = number(grammar, raw)?;
    let digits = value.strip_prefix(['+', '-']).unwrap_or(&value);
    let limit = grammar["max_int_digits"].as_u64().unwrap_or_default();
    if digits.is_empty()
        || !digits.bytes().all(|c| c.is_ascii_digit())
        || (limit > 0 && digits.len() as u64 > limit)
    {
        return None;
    }
    Some(value)
}

pub(crate) fn decimal(raw: &str) -> Option<f64> {
    number(command_grammar()?, raw)?.parse().ok()
}

pub(crate) fn signed_integer(raw: &str) -> Option<String> {
    integer(command_grammar()?, raw)
}

pub(crate) fn nonnegative_integer(raw: &str) -> Option<String> {
    signed_integer(raw).filter(|s| !s.starts_with('-') || s[1..].bytes().all(|c| c == b'0'))
}

fn numeric_value(grammar: &Value, action: &Value, text: &str) -> Result<Option<String>, String> {
    let Some(kind) = action["kind"].as_str() else {
        return Ok(None);
    };
    let real = |s: &str| number(grammar, s).filter(|v| v.parse::<f64>().is_ok());
    let converted = match kind {
        "int" => integer(grammar, text),
        "float" => real(text),
        "_parse_corner_arg" => {
            let pair = text
                .split_once(',')
                .and_then(|(x, y)| Some(format!("{},{}", real(x)?, real(y)?)));
            return pair
                .map(Some)
                .ok_or_else(|| "usa formato x,y para cada esquina".to_owned());
        }
        _ => return Ok(None),
    };
    converted
        .map(Some)
        .ok_or_else(|| format!("invalid {kind} value: {}", quoted(text)))
}

fn check_value(action: &Value, text: &str) -> Option<String> {
    if let Some(items) = action["choices"].as_array()
        && !items.iter().any(|it| it == text)
    {
        let choices = items
            .iter()
            .filter_map(Value::as_str)
            .map(|s| {
                if env!("ARGPARSE_QUOTES") == "1" {
                    quoted(s)
                } else {
                    s.to_string()
                }
            })
            .collect::<Vec<_>>()
            .join(", ");
        return Some(format!(
            "invalid choice: {} (choose from {choices})",
            quoted(text)
        ));
    }
    None
}

// The generated offsets refer to complete UTF-8 strings and are independent
// of the line endings of the host running the build script.
fn layout(def: &Value) -> (&'static str, &'static str) {
    let text = include_str!(concat!(env!("OUT_DIR"), "/cli-help.txt"));
    let width = std::env::var("COLUMNS")
        .ok()
        .and_then(|v| v.parse::<u64>().ok())
        .filter(|&n| n > 0)
        .unwrap_or(80);
    let list = def["layouts"].as_array().unwrap();
    let row = &list[list.partition_point(|r| r[0].as_u64().unwrap() <= width) - 1];
    let span =
        |i: usize| &text[row[i].as_u64().unwrap() as usize..row[i + 1].as_u64().unwrap() as usize];
    (span(1), span(3))
}

fn fail(def: &Value, message: impl std::fmt::Display) -> ExitCode {
    let (usage, _) = layout(def);
    let prog = def["prog"].as_str().unwrap();
    eprint!("{}", lines(&format!("{usage}{prog}: error: {message}\n")));
    ExitCode::from(2)
}
fn help(def: &Value) -> ExitCode {
    print!("{}", lines(layout(def).1));
    ExitCode::SUCCESS
}

fn ignored(def: &Value, flag: &str, value: &str) -> ExitCode {
    fail(
        def,
        format_args!(
            "argument {flag}: ignored explicit argument {}",
            quoted(value)
        ),
    )
}

fn canonical<'a>(def: &'a Value, token: &'a str) -> Result<(&'a str, Option<&'a str>), ExitCode> {
    let (flag, value) = token
        .split_once('=')
        .map_or((token, None), |(k, v)| (k, Some(v)));
    if flag == "-h" {
        return Ok(("--help", value));
    }
    if flag.starts_with("-h") {
        return Ok(("--help", None));
    }
    if !flag.starts_with("--") || flag == "--" && value.is_none() {
        return Ok((flag, value));
    }
    let mut matches = Vec::new();
    for key in std::iter::once("--help").chain(
        def["actions"]
            .as_array()
            .unwrap()
            .iter()
            .filter_map(|a| a["name"].as_str()),
    ) {
        if key == flag {
            return Ok((key, value));
        }
        if key.starts_with(flag) {
            matches.push(key);
        }
    }
    match matches.as_slice() {
        [] => Ok((flag, value)),
        [key] => Ok((key, value)),
        _ => Err(fail(
            def,
            format_args!(
                "ambiguous option: {token} could match {}",
                matches.join(", ")
            ),
        )),
    }
}

// Older argparse stops at the first ambiguous prefix during tokenization,
// even if an earlier action prints help. Newer versions resolve it in order.
fn preflight(def: &Value, args: &[&str]) -> Result<(), ExitCode> {
    for token in args.iter().take_while(|&&s| s != "--") {
        if token.starts_with("--") {
            canonical(def, token)?;
        }
    }
    Ok(())
}

fn parse(grammar: &Value, argv: &[&str]) -> Result<Vec<OsString>, ExitCode> {
    let root = &grammar["root"];
    let early = grammar["early_ambiguity"] == true;
    if early {
        preflight(root, argv)?;
    }
    let mut unknown = Vec::new();
    let mut args = argv.iter().copied().peekable();
    let command = loop {
        let Some(token) = args.next() else {
            return Err(fail(root, "the following arguments are required: command"));
        };
        if token == "--" {
            if args.peek().is_none() {
                continue;
            }
            if grammar["strip_separator"] == true {
                break args.next().unwrap();
            }
            break token;
        }
        let (key, attached) = canonical(root, token)?;
        match key {
            "--help" => {
                return Err(attached.map_or_else(|| help(root), |v| ignored(root, "-h/--help", v)));
            }
            "--version" => {
                if let Some(v) = attached {
                    return Err(ignored(root, key, v));
                }
                print!(
                    "{}",
                    lines(concat!("probraw ", env!("CARGO_PKG_VERSION"), "\n"))
                );
                return Err(ExitCode::SUCCESS);
            }
            _ if option(root, root, token) => unknown.push(token),
            _ => break token,
        }
    };
    if !COMMANDS.contains(&command) {
        let choices = COMMANDS
            .iter()
            .map(|&s| {
                if env!("ARGPARSE_QUOTES") == "1" {
                    quoted(s)
                } else {
                    s.to_owned()
                }
            })
            .collect::<Vec<_>>()
            .join(", ");
        return Err(fail(
            root,
            format_args!(
                "argument command: invalid choice: {} (choose from {choices})",
                quoted(command)
            ),
        ));
    }
    let def = &grammar[command];
    let actions = def["actions"].as_array().unwrap();
    let rest = args.collect::<Vec<_>>();
    if early {
        preflight(def, &rest)?;
    }
    let mut seen = HashSet::new();
    let mut positionals = actions
        .iter()
        .filter(|a| !a["name"].as_str().unwrap().starts_with('-'))
        .peekable();
    let mut multiple = false;
    let mut literal = false;
    let mut paths = reports::Paths::default();
    let mut prepared = vec![OsString::from(command)];
    let mut args = rest.iter().copied().peekable();
    while let Some(token) = args.next() {
        if !literal && token == "--" {
            literal = true;
            if positionals.peek().is_none() && !multiple {
                unknown.push(token);
            }
            continue;
        }
        if literal || !option(grammar, def, token) {
            if let Some(field) = positionals.next() {
                multiple = field["count"] == "+";
                seen.insert(field["name"].as_str().unwrap());
            } else if !multiple {
                unknown.push(token);
                continue;
            }
            paths.positional(token);
            // All positional fields of this application are paths. Distinguish
            // literal names beginning with '-' from switches in native units.
            if token.starts_with('-') {
                prepared.push(std::path::Path::new(".").join(token).into_os_string());
            } else {
                prepared.push(token.into());
            }
            continue;
        }
        let (flag, attached) = canonical(def, token)?;
        if flag == "--help" {
            return Err(attached.map_or_else(|| help(def), |v| ignored(def, "-h/--help", v)));
        }
        let Some(action) = actions.iter().find(|a| a["name"] == flag) else {
            unknown.push(token);
            continue;
        };
        let count = action["count"].as_u64().unwrap() as usize;
        let missing = || {
            let expected = if count == 1 {
                "one argument".to_owned()
            } else {
                format!("{count} arguments")
            };
            fail(def, format_args!("argument {flag}: expected {expected}"))
        };
        seen.insert(flag);
        let mut values = Vec::with_capacity(count);
        if let Some(value) = attached {
            match count {
                0 => return Err(ignored(def, flag, value)),
                1 => values.push(value),
                _ => return Err(missing()),
            }
        } else {
            for _ in 0..count {
                let Some(v) = args.next().filter(|v| {
                    *v != "--" && (action["accepts_options"] == true || !option(grammar, def, v))
                }) else {
                    return Err(missing());
                };
                values.push(v);
            }
        }
        prepared.push(flag.into());
        for v in values {
            paths.option(flag, v);
            if let Some(message) = check_value(action, v) {
                return Err(fail(def, format_args!("argument {flag}: {message}")));
            }
            let numeric = numeric_value(grammar, action, v)
                .map_err(|message| fail(def, format_args!("argument {flag}: {message}")))?;
            if let Some(n) = numeric {
                prepared.push(n.into());
            } else if v.starts_with('-') {
                // The grammar accepted this value, including a lone dash or
                // a filename with spaces. Keep it attached through dispatch.
                prepared.pop();
                prepared.push(format!("{flag}={v}").into());
            } else {
                prepared.push(v.into());
            }
        }
    }
    let required = actions
        .iter()
        .filter(|a| a["required"] == true)
        .filter_map(|a| a["name"].as_str())
        .filter(|n| !seen.contains(n))
        .collect::<Vec<_>>();
    if !required.is_empty() {
        return Err(fail(
            def,
            format_args!(
                "the following arguments are required: {}",
                required.join(", ")
            ),
        ));
    }
    if !unknown.is_empty() {
        return Err(fail(
            root,
            format_args!("unrecognized arguments: {}", unknown.join(" ")),
        ));
    }
    paths.check(command)?;
    Ok(prepared)
}

pub fn invoke(command: &str, native: impl FnOnce(&[OsString]) -> Option<ExitCode>) -> ExitCode {
    let original: Vec<_> = std::env::args_os().skip(1).collect();
    let Some(input) = original
        .iter()
        .map(|a| a.to_str())
        .collect::<Option<Vec<_>>>()
    else {
        return crate::original::run(&original);
    };
    if let Some(grammar) = command_grammar() {
        let prepared = match parse(grammar, &input) {
            Ok(argv) => argv,
            Err(code) => return code,
        };
        if prepared[0] == command {
            if let Some(code) = native(&prepared[1..]) {
                return code;
            }
        } else if command == crate::cli::ROOT
            && let Some(name) = prepared[0].to_str()
            && let Ok(matches) = crate::cli::command().try_get_matches_from(
                std::iter::once(OsString::from(crate::cli::ROOT)).chain(prepared.iter().cloned()),
            )
            && let Some(sub) = matches.subcommand_matches(name)
            && let Some(code) = crate::units::dispatch(name, sub)
        {
            return code;
        }
    } else if !original.is_empty()
        && command != crate::cli::ROOT
        && let Some(code) = native(&original[1..])
    {
        return code;
    }
    crate::original::run(&original)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn native_options_preserve_leading_hyphens_and_do_not_swallow_switches() {
        let g = command_grammar().unwrap();
        for value in ["-", "-34", "- un informe.json"] {
            let args = parse(g, &["metadata", "foto.tiff", "--out", value, "--no-c2pa"]).unwrap();
            assert_eq!(args[2], OsString::from(format!("--out={value}")));
            assert_eq!(args[3], "--no-c2pa");
        }
        let args = parse(
            g,
            &[
                "develop",
                "--out=-out.tiff",
                "--recipe=-r.json",
                "--",
                "-raw.tiff",
            ],
        )
        .unwrap();
        assert_eq!(args[1], "--out=-out.tiff");
        assert_eq!(args[2], "--recipe=-r.json");
        let literal = std::path::Path::new(".").join("-raw.tiff");
        assert_eq!(args[3], literal.as_os_str());
        assert_eq!(
            parse(g, &["metadata", "foto.tiff", "--out", "--no-c2pa"]),
            Err(ExitCode::from(2))
        );
    }
}
