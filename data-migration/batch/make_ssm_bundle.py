"""캠퍼스 밖이라 ssh가 막힐 때, 정콩이 AWS 콘솔 Session Manager에 붙여 넣어 직접 돌릴 고치기 묶음을 만든다(2026-11-09).

사용(data-migration/에서, 고치기는 넣을 순서대로):
  python3 batch/make_ssm_bundle.py --name fix_20261109 relink_photo_20261109 menufix_20261109

work/batch/<고치기>/의 batch.sql과 preflight.sql을 모으고 batch/ssm_run.sh를 run.sh로 넣어 tar.gz를 만든 뒤 base64 줄로 바꾼다.
결과는 work/ssm/<name>/의 steps.html(단계마다 복사 버튼), steps.txt(같은 명령), payload-<n>.txt(붙여 넣을 덩어리)다.
서버에서는 ec2-user로 바꾸고 ~/yeogidam-migration에서 덩어리를 붙여 넣은 뒤 sha256을 맞추고, bash run.sh check, dump, apply 순서로 돌린다.
"""
import argparse
import base64
import datetime as dt
import gzip
import hashlib
import html
import io
import os
import re
import tarfile

from make_batch import ROOT

# 고치기 SQL이 넣는 사진 키. run.sh apply가 S3에 모두 있는지 본 뒤에만 넣는다(2026-12-26).
THUMB_KEY = re.compile(rb"yeogidam/prod/(?:instagram|place)-thumbnails/[A-Za-z0-9_-]+\.(?:webp|jpg)")
RUN_TEMPLATE = os.path.join(ROOT, "batch", "ssm_run.sh")
LINE = 76
PART_CHARS = 12000  # 덩어리 하나에 붙여 넣는 base64 글자 수(넘으면 덩어리를 나눈다)


def s3_place():
    """upload_thumbnails.py의 버킷과 리전을 글자로 읽는다(그 파일은 부르면 local.env의 접속 값을 찾는다)."""
    text = open(os.path.join(ROOT, "upload_thumbnails.py"), encoding="utf-8").read()
    return [re.search(rf'^{name} = "([^"]+)"$', text, re.M).group(1) for name in ("BUCKET", "REGION")]


def add(tar, path, data, mode, mtime):
    info = tarfile.TarInfo(path)
    info.size, info.mode, info.mtime = len(data), mode, mtime
    tar.addfile(info, io.BytesIO(data))


def build_tgz(name, fixes, target, stage):
    files, sums, cuts, keys = {}, [], [], set()
    for fix in fixes:
        folder = os.path.join(ROOT, "work", "batch", fix)
        batch = open(os.path.join(folder, "batch.sql"), "rb").read()
        preflight = open(os.path.join(folder, "preflight.sql"), "rb").read()
        files[f"batch-{fix}.sql"] = batch
        keys |= set(THUMB_KEY.findall(batch))
        # 확인 부분은 batch.sql 앞부분과 같아서 묶음에 다시 넣지 않고 서버에서 잘라 만든다(run.sh unpack).
        if batch.startswith(preflight):
            cuts.append(f"{fix} {len(preflight)}")
        else:
            files[f"preflight-{fix}.sql"] = preflight
        for kind, data in (("batch", batch), ("preflight", preflight)):
            sums.append(f"{hashlib.sha256(data).hexdigest()}  {kind}-{fix}.sql")
    files["PREFLIGHT"] = ("".join(f"{line}\n" for line in cuts)).encode("utf-8")
    files["THUMB_KEYS"] = b"".join(key + b"\n" for key in sorted(keys))
    sums.append(f"{hashlib.sha256(files['THUMB_KEYS']).hexdigest()}  THUMB_KEYS")
    bucket, region = s3_place()
    run = open(RUN_TEMPLATE, encoding="utf-8").read()
    run = run.replace("__FIXES__", " ".join(fixes)).replace("__TARGET__", target).replace("__STAGE__", stage)
    run = run.replace("__BUCKET__", bucket).replace("__REGION__", region)
    files["run.sh"] = run.encode("utf-8")
    sums.append(f"{hashlib.sha256(files['run.sh']).hexdigest()}  run.sh")
    files["SHA256SUMS"] = ("\n".join(sums) + "\n").encode("utf-8")
    # 같은 입력이면 같은 덩어리가 나오도록 파일 시각은 batch.sql 시각으로, gzip 머리 시각은 0으로 둔다.
    mtime = int(max(os.path.getmtime(os.path.join(ROOT, "work", "batch", fix, "batch.sql")) for fix in fixes))
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for path, data in files.items():
            add(tar, f"{name}/{path}", data, 0o700 if path == "run.sh" else 0o600, mtime)
    return gzip.compress(buf.getvalue(), compresslevel=9, mtime=0), sums


def steps(name, fixes, b64_text, parts):
    b64_sha = hashlib.sha256(b64_text.encode("ascii")).hexdigest()
    items = [
        ("Session Manager 열기", "AWS 콘솔 EC2 → 인스턴스에서 운영 앱 서버를 고르고 연결 → Session Manager → 연결을 누릅니다.", None, None),
        ("ec2-user로 바꾸기", "셸이 ssm-user로 열리므로 data migration 폴더 주인인 ec2-user로 바꿉니다.", "sudo su - ec2-user", None),
        ("작업 폴더로 가기", "접속 파일(my.cnf)과 덤프가 있는 폴더입니다. 새로 만드는 파일은 주인만 읽게 합니다.",
         "cd ~/yeogidam-migration && umask 077", None),
    ]
    for i, part in enumerate(parts, 1):
        items.append((f"덩어리 {i}/{len(parts)} 붙여 넣기",
                      "복사해서 붙여 넣은 뒤 Enter를 누릅니다. > 표시가 줄마다 찍히다가 프롬프트로 돌아오면 끝입니다.", part, None))
    items += [
        ("풀고 확인하기", "붙여 넣은 글자의 sha256을 맞춘 뒤 풀고, 확인 부분 파일을 만든 뒤 묶음 안 파일의 sha256을 다시 맞춥니다.",
         f"echo '{b64_sha}  {name}.b64' | sha256sum -c && base64 -d {name}.b64 > {name}.tgz && tar xzf {name}.tgz "
         f"&& cd {name} && bash run.sh unpack",
         "모든 줄이 OK여야 합니다. FAILED가 나오면 덩어리 1부터 다시 붙여 넣습니다."),
        ("확인 부분 돌리기", "운영은 읽기만 하고 작업용 DB에 작업 표만 씁니다. 고치기마다 assert와 미리 보기 표가 나옵니다.",
         "bash run.sh check", "화면 출력을 data-migration 창에 그대로 보내 주세요. 숫자를 맞춰 보고 다음 단계를 말씀드립니다."),
        ("덤프 남기기", "운영 DB와 작업용 DB 덤프를 ~/yeogidam-migration에 남깁니다(1분쯤 걸립니다).",
         "bash run.sh dump", "Dump completed 두 줄을 봅니다."),
        ("넣기", f"고치기를 {', '.join(fixes)} 순서로 넣습니다. 앞의 고치기가 멈추면 뒤는 돌리지 않습니다.",
         "bash run.sh apply", "화면 출력을 data-migration 창에 그대로 보내 주세요."),
    ]
    return items, b64_sha


def write_txt(path, items):
    lines = []
    for i, (title, desc, cmd, after) in enumerate(items, 1):
        lines.append(f"{i}. {title}: {desc}")
        if cmd:
            lines.append(cmd if "\n" not in cmd else cmd.split("\n", 1)[0] + "\n  ...(덩어리 파일 참고)")
        if after:
            lines.append(f"   → {after}")
        lines.append("")
    open(path, "w", encoding="utf-8").write("\n".join(lines))


PAGE = """<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>운영 반영 순서</title>
<style>
:root {{ --bg: #f6f7f5; --card: #ffffff; --fg: #1d2420; --muted: #5d6862; --line: #d9dfdb; --code: #eef2ef;
        --accent: #1f6f50; --accent-fg: #ffffff; --warn: #8a4b0f; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg: #141816; --card: #1c211e; --fg: #e4ebe6;
        --muted: #9aa7a0; --line: #2e3631; --code: #232a26; --accent: #5cc49a; --accent-fg: #0d1a13; --warn: #e3a35f; color-scheme: dark }} }}
:root[data-theme="dark"] {{ --bg: #141816; --card: #1c211e; --fg: #e4ebe6; --muted: #9aa7a0; --line: #2e3631; --code: #232a26;
        --accent: #5cc49a; --accent-fg: #0d1a13; --warn: #e3a35f; color-scheme: dark }}
body {{ background: var(--bg); color: var(--fg); font: 15px/1.6 -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Noto Sans KR", sans-serif;
        padding-inline: 16px; padding-block: 24px 48px; }}
main {{ max-width: 860px; margin: 0 auto; display: grid; gap: 14px; }}
h1 {{ font-size: 22px; margin: 0; text-wrap: balance; }}
.meta {{ color: var(--muted); margin: 0; }}
.meta code {{ font-size: 13px; }}
ol {{ list-style: none; padding: 0; margin: 0; display: grid; gap: 12px; }}
li {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: 14px 16px; min-width: 0; }}
.head {{ display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap; }}
.num {{ font-variant-numeric: tabular-nums; color: var(--accent); font-weight: 700; }}
.title {{ font-weight: 700; }}
.desc, .after {{ margin: 6px 0 0; color: var(--muted); }}
.after {{ color: var(--warn); }}
.cmd {{ display: flex; gap: 8px; align-items: flex-start; margin-top: 10px; }}
pre {{ flex: 1; min-width: 0; margin: 0; background: var(--code); border-radius: 8px; padding: 10px 12px; overflow: auto;
       font: 13px/1.5 ui-monospace, SFMono-Regular, Menlo, monospace; white-space: pre; }}
pre.big {{ max-height: 9em; }}
button {{ flex: none; background: var(--accent); color: var(--accent-fg); border: 0; border-radius: 8px; padding: 8px 12px;
          font: inherit; font-weight: 600; cursor: pointer; }}
button.done {{ opacity: .75; }}
</style>
<main>
<h1>운영 반영 순서</h1>
<p class="meta">묶음 <code>{name}</code>, 만든 시각 {made}. 고치기 {fixes}를 Session Manager에서 차례로 넣습니다.</p>
<ol>
{items}
</ol>
</main>
<script>
document.querySelectorAll('button[data-copy]').forEach(function (btn) {{
  btn.addEventListener('click', function () {{
    var el = document.getElementById(btn.dataset.copy);
    var done = function () {{ btn.textContent = '복사됨'; btn.classList.add('done'); }};
    var fallback = function () {{
      var range = document.createRange(); range.selectNodeContents(el);
      var sel = window.getSelection(); sel.removeAllRanges(); sel.addRange(range);
      try {{ document.execCommand('copy') ? done() : (btn.textContent = 'Cmd+C로 복사'); }} catch (e) {{ btn.textContent = 'Cmd+C로 복사'; }}
    }};
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      navigator.clipboard.writeText(el.textContent).then(done, fallback);
    }} else {{ fallback(); }}
  }});
}});
</script>
"""


def write_html(path, name, fixes, items):
    rows = []
    for i, (title, desc, cmd, after) in enumerate(items, 1):
        part = [f'<li><div class="head"><span class="num">{i}</span><span class="title">{html.escape(title)}</span></div>',
                f'<p class="desc">{html.escape(desc)}</p>']
        if cmd:
            big = ' class="big"' if "\n" in cmd else ""
            part.append(f'<div class="cmd"><pre id="c{i}"{big}>{html.escape(cmd)}</pre>'
                        f'<button type="button" data-copy="c{i}">복사</button></div>')
        if after:
            part.append(f'<p class="after">{html.escape(after)}</p>')
        rows.append("".join(part) + "</li>")
    made = dt.datetime.now().strftime("%m-%d %H:%M")
    page = PAGE.format(name=html.escape(name), made=made, fixes=html.escape(", ".join(fixes)), items="\n".join(rows))
    open(path, "w", encoding="utf-8").write(page)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("fixes", nargs="+", help="work/batch/ 아래 고치기 폴더 이름(넣을 순서대로)")
    parser.add_argument("--name", required=True, help="묶음 이름(서버 폴더 이름이 된다, 예: fix_20261109)")
    parser.add_argument("--target", default="yeogidam")
    parser.add_argument("--stage", default="yeogidam_migration")
    args = parser.parse_args()

    tgz, sums = build_tgz(args.name, args.fixes, args.target, args.stage)
    b64 = base64.b64encode(tgz).decode("ascii")
    lines = [b64[i:i + LINE] for i in range(0, len(b64), LINE)]
    count = -(-len(b64) // PART_CHARS)
    per_part = -(-len(lines) // count)
    chunks = [lines[i:i + per_part] for i in range(0, len(lines), per_part)]
    parts = [f"cat {'>' if n == 0 else '>>'} {args.name}.b64 <<'EOF'\n" + "\n".join(chunk) + "\nEOF"
             for n, chunk in enumerate(chunks)]
    items, b64_sha = steps(args.name, args.fixes, "\n".join(lines) + "\n", parts)

    out_dir = os.path.join(ROOT, "work", "ssm", args.name)
    os.makedirs(out_dir, mode=0o700, exist_ok=True)
    old = os.umask(0o077)
    try:
        open(os.path.join(out_dir, f"{args.name}.tgz"), "wb").write(tgz)
        for n, part in enumerate(parts, 1):
            open(os.path.join(out_dir, f"payload-{n}.txt"), "w", encoding="utf-8").write(part + "\n")
        write_txt(os.path.join(out_dir, "steps.txt"), items)
        write_html(os.path.join(out_dir, "steps.html"), args.name, args.fixes, items)
    finally:
        os.umask(old)
    print(f"묶음 {args.name}: 고치기 {', '.join(args.fixes)}, tgz {len(tgz)}바이트, base64 {len(b64)}자, 덩어리 {len(parts)}개")
    print("\n".join(sums))
    print(f"붙여 넣은 base64 파일 sha256 {b64_sha}")
    print(f"\n파일: {os.path.relpath(out_dir, ROOT)}/steps.html, steps.txt, payload-1..{len(parts)}.txt")


if __name__ == "__main__":
    main()
