"""macOS local store. Commands: search, init, revision, put, archive, delete."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile

import engramory_doctor as doctor
from engramory_check import crossed, env_positive_int, line_count

INDEX = "MEMORY.md"
LIMIT = 1024 * 1024
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SECRET = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----|(?:sk-|gh[pousr]_|github_pat_|AKIA|xox[baprs]-)[\w-]{12,}"
    r"|(?:bearer|basic)\s+[a-z0-9._~+/=-]{8,}"
    r"|(?:password|passwd|api[ _-]?key|secret|token|cookie|authorization|recovery[ _-]?code|密码|口令|密钥|恢复码)"
    r"[\x22'\s]*[:=：]\s*\S|://[^/\s:@]+:[^/\s@]+@"
    r"|\beyJ[\w-]+\.[\w-]+\.[\w-]+", re.I)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path, cap=LIMIT):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "拒绝链接或特殊文件")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        data = f.read(cap + 1)
    require(len(data) <= cap, "文件过大")
    return data


def replace(path, data):
    if data is None:
        path.unlink()
        return
    tmp = tempfile.NamedTemporaryFile(dir=path.parent, prefix=".engramory-", delete=False)
    try:
        with tmp:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def revision(index, note):
    return hashlib.sha256(index + b"\0" + (b"-" if note is None else b"+" + note)).hexdigest()


def budget(raw):
    lines = line_count(raw.decode("utf-8-sig"))
    for level, count, kib in (("HARD", 200, 25), ("WARN", 150, 20)):
        cap = min(count, env_positive_int("ENGRAMORY_" + level, count))
        size = min(kib * 1024, env_positive_int("ENGRAMORY_" + level + "_BYTES", kib * 1024))
        if crossed(lines, len(raw), cap, size):
            return level, lines, len(raw)
    return "OK", lines, len(raw)


def prepare(index, slug, action, data):
    text = index.decode("utf-8-sig")
    rows = text.splitlines(keepends=True)
    target = slug + ".md"
    pointers = doctor.POINTER_RE.findall(text)
    require(all(p == target or Path(p).name.casefold() != target.casefold()
                for p in pointers), "存在别名或非标准指针")
    positions = [i for i, row in enumerate(rows) if target in doctor.POINTER_RE.findall(row)]
    require(len(positions) <= 1, "重复指针")
    if positions:
        row = rows[positions[0]].strip()
        require(re.fullmatch(r"- \[[^\]]+\]\(" + re.escape(target) + r"\)(?:\s+.*)?", row)
                and row.count("](") == 1, "非标准指针，请先审查")
    note = None
    if action == "put":
        require(isinstance(data, dict) and set(data) == {"note", "label"}, "需要 note 和 label")
        body, label = data["note"], data["label"]
        require(isinstance(body, str) and isinstance(label, str) and 0 < len(label.strip()) <= 160
                and not re.search(r"[\[\]\x00-\x1f]", label) and len(label.splitlines()) == 1, "标签无效")
        require(not SECRET.search(body + "\n" + label) and "\0" not in body, "疑似敏感信息，已拦截")
        fields, content = doctor.parse_frontmatter(body)
        require(fields and fields.get("name") == slug and content.strip(), "笔记名称或正文无效")
        issues = []
        doctor.validate_fields(target, fields, content, issues)
        require(not issues and fields.get("status", "active") != "archived"
                and (not fields.get("superseded_by") or fields.get("status") == "stale"),
                "元数据无效或应先归档")
        header = body.split("\n---", 1)[0].splitlines()
        require(len(header) < 128 and all(len(line.encode()) < 4096 for line in header), "头部过长")
        note = body.encode()
        require(len(note) <= LIMIT, "新笔记过大")
        line = f"- [{label}]({target})"
        nl = "\r\n" if "\r\n" in text else "\n"
        if positions:
            rows[positions[0]] = line + nl
        else:
            section = "## " + fields["type"]
            at = next((i for i, r in enumerate(rows) if r.strip() == section), None)
            if at is None:
                rows.append(nl + section + nl + line + nl)
            else:
                rows[at] = rows[at].rstrip("\r\n") + nl
                rows.insert(at + 1, line + nl)
    else:
        require(positions, "缺少活动指针")
        rows.pop(positions[0])
    new = "".join(rows).encode()
    if index.startswith(b"\xef\xbb\xbf"):
        new = b"\xef\xbb\xbf" + new
    require(not SECRET.search(new.decode()), "索引疑似含敏感信息")
    result = budget(new)
    require(result[0] != "HARD" or (action != "put" and len(new) < len(index)),
            "OVER：索引超限，先整理")
    return new, note, result


def checked_graph(root, index, slug, note):
    records = {}
    for target in doctor.POINTER_RE.findall(index.decode("utf-8-sig")):
        if doctor.REMOTE_RE.match(target):
            continue
        key = Path(target).stem
        require(SLUG.fullmatch(key) and target == key + ".md" and key != "memory",
                "非标准活动指针")
        require(key not in records, "重复指针")
        if key == slug and note is not None:
            text = note.decode()
        else:
            path = root / target
            info = path.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, "无效笔记")
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
                lines = []
                for _ in range(128):
                    line = f.readline(4097)
                    require(len(line) <= 4096, "头部过长")
                    lines.append(line)
                    if not line or (len(lines) > 1 and line.strip() == b"---"):
                        break
            text = b"".join(lines).decode("utf-8-sig")
        fields, _ = doctor.parse_frontmatter(text)
        require(fields and fields.get("name") == key and not fields.get("__duplicate__"),
                "活动笔记头部冲突")
        records[key] = fields
    require(not doctor.graph_issues(records), "替代链失效或循环，检查后再写入")


def search(index, query):
    terms = set(query.casefold().split())
    require(0 < len(terms) <= 12 and len(query) <= 200, "请输入短关键词")
    hits = []
    for line in index.decode("utf-8-sig").splitlines():
        for target in doctor.POINTER_RE.findall(line):
            if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*\.md", target):
                continue
            score = sum(t in line.casefold() for t in terms)
            if score:
                hits.append((-score, target))
    return json.dumps([f for _, f in sorted(set(hits))[:10]])


def commit(changes):
    applied = []
    try:
        for path, old, new in changes:
            require(read(path, doctor.MAX_NOTE_BYTES) == old, "外部修改冲突")
            if new != old:
                replace(path, new)
                applied.append((path, old, new))
        for path, _, new in changes:
            require(read(path, doctor.MAX_NOTE_BYTES) == new, "写后核对失败")
    except BaseException:
        try:
            for path, old, new in reversed(applied):
                require(read(path, doctor.MAX_NOTE_BYTES) == new, "恢复冲突")
                replace(path, old)
        except BaseException:
            raise ValueError("回滚未完成，停止写入并检查索引与笔记") from None
        raise


def run(root, action, slug="", expected="", data=None):
    require(root.is_absolute() and not root.is_symlink() and root.resolve() == root,
            "请使用已批准的真实绝对路径")
    if action == "init":
        root.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        idx = root / INDEX
        index = read(idx)
        if action == "init":
            require(index is None and not any(root.iterdir()), "只能初始化空目录")
            commit([(idx, None, b"# Memory Index\n")])
            return "initialized"
        require(index is not None, "缺少索引")
        if action == "search":
            return search(index, slug)
        require(SLUG.fullmatch(slug) and len(slug) <= 100 and slug != "memory", "slug 无效")
        path = root / (slug + ".md")
        old = read(path, doctor.MAX_NOTE_BYTES)
        key = revision(index, old)
        if action == "revision":
            return key
        require(expected == key, "版本冲突，重新读取后合并")
        require(action in ("put", "archive", "delete"), "未知操作")
        linked = path.name in doctor.POINTER_RE.findall(index.decode("utf-8-sig"))
        require(linked == (old is not None), "索引和文件不一致，先检查")
        new, note, result = prepare(index, slug, action, data)
        if note is not None:
            fields, _ = doctor.parse_frontmatter(note.decode())
            if old is not None:
                previous, _ = doctor.parse_frontmatter(old.decode("utf-8-sig"))
                require(previous and all(previous.get(k) == fields[k] for k in ("type", "created")),
                        "类型或创建日期冲突")
            successor = fields.get("superseded_by")
            if successor:
                require(successor != slug and successor + ".md" in doctor.POINTER_RE.findall(new.decode())
                        and read(root / (successor + ".md")), "替代项不可用")
        checked_graph(root, new, slug, note)
        changes = []
        if action == "archive":
            folder = root / "archive"
            require(not folder.is_symlink(), "拒绝归档目录链接")
            folder.mkdir(mode=0o700, exist_ok=True)
            dest = folder / path.name
            require(not SECRET.search(old.decode("utf-8-sig")), "归档内容疑似含敏感信息")
            require(read(dest) is None, "已有同名归档，不覆盖")
            changes.append((dest, None, old))
        pointer = (idx, index, new)
        item = (path, old, note)
        changes.extend([item, pointer] if note is not None else [pointer, item])
        commit(changes)
        return f"{action} verified: {result[0]} {result[1]} lines / {result[2]} B"
    finally:
        os.close(fd)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("action", choices=["search", "init", "revision", "put", "archive", "delete"])
    parser.add_argument("slug", nargs="?", default="")
    parser.add_argument("--expect", dest="expected", default="")
    args = parser.parse_args()
    try:
        data = None
        if args.action == "put":
            raw = sys.stdin.buffer.read(2 * LIMIT + 1)
            require(len(raw) <= 2 * LIMIT, "输入过大")
            data = json.loads(raw)
        print(run(**vars(args), data=data))
        return 0
    except BlockingIOError:
        print("记忆库正忙，请稍后重读")
    except (UnicodeError, json.JSONDecodeError, RecursionError, TypeError, AttributeError):
        print("输入格式异常")
    except ValueError as err:
        print(err if type(err) is ValueError else "格式异常")
    except OSError as err:
        print("文件操作失败，检查权限和空间", err.errno)
    return 1


if __name__ == "__main__":
    sys.exit(main())
