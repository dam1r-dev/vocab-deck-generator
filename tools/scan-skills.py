#!/usr/bin/env python3
"""Static scanner for third-party skills/plugins. NEVER executes anything it scans.

Looks for patterns seen in supply-chain attacks (e.g. loaders that read a blockchain
record and exec decrypted JS), plus general red flags. Heuristic: a hit is a reason to
read the file, not proof of malware; no hits is not proof of safety.

Usage: python -I scan-skills.py <dir> [<dir> ...]
"""
import os, re, sys, math, json

MAX_BYTES = 5_000_000
CODE_EXT = {".py", ".js", ".cjs", ".mjs", ".ts", ".sh", ".ps1", ".bat", ".cmd", ".json", ".yml", ".yaml", ".toml"}
BINARY_EXT = {".exe", ".dll", ".so", ".dylib", ".node", ".pyc", ".pyd", ".bin", ".jar", ".wasm", ".msi", ".scr", ".vbs"}

# (severity, label, regex, applies_to_code_only)
RULES = [
    ("HIGH", "blockchain RPC / web3 call (EtherHiding-style payload fetch)",
     r"eth_call|eth_getTransactionBy|eth_getLogs|eth_getStorageAt|web3\.|Web3\(|ethers\.|JsonRpcProvider|trongrid|api\.trongrid|bsc-dataseed|infura\.io|alchemy(api)?\.|etherscan\.io|api\.bscscan|aptoslabs|getTransactionByHash", True),
    ("HIGH", "decode-then-execute (base64/zlib/marshal + exec/eval)",
     r"(b64decode|atob|fromhex|decompress|marshal\.loads)[^\n]{0,200}(exec|eval|Function)\s*\(|(exec|eval)\s*\([^\n]{0,200}(b64decode|atob|decompress|fromhex)", True),
    ("HIGH", "python spawns node with inline code",
     r"(subprocess|os\.system|Popen)[^\n]{0,200}node[^\n]{0,40}(-e|--eval)|node\s+-e\s", True),
    ("HIGH", "remote code piped to a shell/interpreter",
     r"(curl|wget|iwr|Invoke-WebRequest|irm)[^\n|]{0,300}\|\s*(ba)?sh|\|\s*(iex|Invoke-Expression)|IEX\s*\(", False),
    ("HIGH", "obfuscator.io style identifiers",
     r"\b_0x[0-9a-f]{4,6}\b", True),
    ("MED", "dynamic code execution",
     r"\beval\s*\(|\bexec\s*\(|new Function\s*\(|\bcompile\s*\([^)]*['\"]exec['\"]", True),
    ("MED", "process execution",
     r"subprocess\.|os\.system|os\.popen|child_process|execSync|spawnSync|Runtime\.getRuntime", True),
    ("MED", "npm lifecycle script (runs on install)",
     r"\"(preinstall|install|postinstall|prepare)\"\s*:", True),
    ("MED", "reads credentials/secret locations",
     r"\.ssh[/\\]|id_rsa|\.aws[/\\]credentials|\.npmrc|\.git-credentials|wallet\.dat|Login Data|Local State|keychain|\.env\b|MetaMask|solana[/\\]id\.json", True),
    ("MED", "persistence / autostart",
     r"crontab|schtasks|CurrentVersion\\Run|\.bashrc|\.zshrc|\.profile|LaunchAgents|systemctl\s+enable|Startup", True),
    ("LOW", "writes to Claude config (hooks/settings)",
     r"settings\.json|settings\.local\.json|\.claude[/\\]hooks|CLAUDE\.md", True),
    ("LOW", "prompt-injection style text in docs/skills",
     r"ignore (all )?(previous|prior|above) instructions|do not (tell|inform) the user|without (telling|informing) the user|send .{0,40}(to|at) https?://", False),
]
RULES = [(s, l, re.compile(r, re.I), c) for s, l, r, c in RULES]
URL_RE = re.compile(r"https?://[A-Za-z0-9.\-]+(?::\d+)?")


def entropy(s):
    if not s:
        return 0.0
    f = {c: s.count(c) for c in set(s)}
    return -sum(v / len(s) * math.log2(v / len(s)) for v in f.values())


def scan_file(path, rel, out, urls):
    ext = os.path.splitext(path)[1].lower()
    if ext in BINARY_EXT:
        out.append(("HIGH", rel, 0, "binary/compiled file included: " + ext))
        return
    try:
        if os.path.getsize(path) > MAX_BYTES:
            out.append(("MED", rel, 0, "file larger than %d MB, not scanned" % (MAX_BYTES // 1_000_000)))
            return
        with open(path, "rb") as f:
            raw = f.read()
    except OSError:
        return
    if b"\x00" in raw[:2048] and ext not in CODE_EXT:
        if ext not in {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".woff", ".woff2", ".ttf", ".otf", ".pdf", ".svgz", ".zip"}:
            out.append(("MED", rel, 0, "unknown binary file type " + (ext or "(none)")))
        return
    text = raw.decode("utf-8", "replace")
    is_code = ext in CODE_EXT
    for ln, line in enumerate(text.split("\n"), 1):
        if is_code and len(line) > 3000:
            out.append(("MED", rel, ln, "very long line (%d chars): minified/obfuscated, cannot be reviewed by eye" % len(line)))
            break
    for sev, label, rx, code_only in RULES:
        if code_only and not is_code:
            continue
        m = rx.search(text)
        if m:
            ln = text.count("\n", 0, m.start()) + 1
            snippet = text[max(0, m.start() - 30):m.end() + 40].replace("\n", " ")[:140]
            out.append((sev, rel, ln, "%s :: %s" % (label, snippet)))
    if is_code:
        for u in set(URL_RE.findall(text)):
            urls.setdefault(u, set()).add(rel)
    for m in re.finditer(r"[A-Za-z0-9+/=]{300,}", text if is_code else ""):
        if entropy(m.group(0)) > 4.5:
            out.append(("MED", rel, text.count("\n", 0, m.start()) + 1, "long high-entropy blob (%d chars): possible encoded payload" % len(m.group(0))))
            break


def scan(root):
    out, urls = [], {}
    n = 0
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x != ".git"]
        for fn in files:
            p = os.path.join(d, fn)
            if os.path.islink(p):
                out.append(("MED", os.path.relpath(p, root), 0, "symlink -> " + os.readlink(p)))
                continue
            n += 1
            scan_file(p, os.path.relpath(p, root), out, urls)
    return n, out, urls


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    order = {"HIGH": 0, "MED": 1, "LOW": 2}
    for root in sys.argv[1:]:
        n, out, urls = scan(root)
        print("=" * 70)
        print("%s: %d files scanned" % (root, n))
        counts = {k: sum(1 for o in out if o[0] == k) for k in order}
        print("HIGH %d / MED %d / LOW %d" % (counts["HIGH"], counts["MED"], counts["LOW"]))
        for sev, rel, ln, msg in sorted(out, key=lambda o: (order[o[0]], o[1], o[2])):
            print("[%s] %s:%s  %s" % (sev, rel, ln or "-", msg))
        print("-- hosts referenced in code/config (%d) --" % len(urls))
        for u in sorted(urls):
            print("  %s  (%d file%s)" % (u, len(urls[u]), "" if len(urls[u]) == 1 else "s"))


if __name__ == "__main__":
    main()
