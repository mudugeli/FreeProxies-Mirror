#!/usr/bin/env python3
"""Make sub.yaml a usable mihomo/FlClash config.

1. drop proxy entries that are not valid YAML (e.g. nested quotes in name)
2. coerce string ports like "19999?" to int (mihomo requires uint16)
3. if the file has no proxy-groups / rules (upstream subconverter only
   emits a bare `proxies:` list), append a select group + url-test group
   and a MATCH rule so FlClash shows usable proxy groups.
"""
import pathlib

import yaml

PATH = pathlib.Path("./sub.yaml")


def coerce_port(node):
    port = node.get("port")
    if isinstance(port, bool):
        return None
    if isinstance(port, int):
        return port if 0 < port < 65536 else None
    if isinstance(port, str):
        digits = "".join(ch for ch in port if ch.isdigit())
        if digits:
            p = int(digits)
            if 0 < p < 65536:
                node["port"] = p
                return p
    return None


def load_doc(text):
    """Return (doc, dropped_line_numbers)."""
    try:
        doc = yaml.safe_load(text)
        if isinstance(doc, dict) and isinstance(doc.get("proxies"), list):
            return doc, []
    except Exception:
        pass
    # fallback: upstream one-line-per-node format may contain invalid lines
    proxies = []
    dropped = []
    for i, ln in enumerate(text.split("\n"), 1):
        if ln.startswith("- {"):
            try:
                parsed = yaml.safe_load(ln)
                node = parsed[0] if isinstance(parsed, list) and parsed else None
                if not isinstance(node, dict) or not node.get("name"):
                    raise ValueError("not a proxy mapping")
                proxies.append(node)
            except Exception:
                dropped.append(i)
    return {"proxies": proxies}, dropped


def main():
    text = PATH.read_text(encoding="utf-8")
    doc, dropped = load_doc(text)

    proxies = []
    coerced = 0
    for node in doc.get("proxies", []):
        if not isinstance(node, dict) or not node.get("name"):
            continue
        raw_port = node.get("port")
        if coerce_port(node) is None:
            continue
        if isinstance(raw_port, str):
            coerced += 1
        proxies.append(node)
    doc["proxies"] = proxies

    appended = False
    if not doc.get("proxy-groups"):
        seen = set()
        uniq = []
        for node in proxies:
            n = node["name"]
            if n not in seen:
                seen.add(n)
                uniq.append(n)
        doc["mode"] = "rule"
        doc["proxy-groups"] = [
            {
                "name": "节点选择",
                "type": "select",
                "proxies": ["自动选择", "DIRECT"] + uniq,
            },
            {
                "name": "自动选择",
                "type": "url-test",
                "proxies": uniq,
                "url": "http://www.gstatic.com/generate_204",
                "interval": 300,
                "tolerance": 50,
            },
        ]
        doc["rules"] = ["MATCH,节点选择"]
        appended = True

    PATH.write_text(
        yaml.safe_dump(doc, allow_unicode=True, sort_keys=False, width=1000000),
        encoding="utf-8",
    )
    yaml.safe_load(PATH.read_text(encoding="utf-8"))
    print(
        "sanitize: dropped %d lines %s; coerced ports %d; appended groups=%s; proxies=%d"
        % (len(dropped), dropped[:20], coerced, appended, len(proxies))
    )


if __name__ == "__main__":
    main()
