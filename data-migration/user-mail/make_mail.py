"""batch가 실패에서 성공으로 바꾼 공유마다, 공유한 회원에게 보낼 안내 메일 HTML을 만든다. 메일은 보내지 않는다.

사용(data-migration/에서):
  python3 user-mail/make_mail.py --batch 11 --name <회원번호>=<이름> --open
  python3 user-mail/make_mail.py --batch 11 --list          # 회원과 게시물만 보고 파일은 만들지 않는다

운영 RDS를 읽기만 한다(user-mail/sql/converted_shares.sql, 운영 앱 서버의 ~/yeogidam-migration/my.cnf). 닉네임과 이메일은 읽지 않으므로
받는 사람 이름은 --name 회원번호=이름으로 넘기고, 넘기지 않으면 「회원」으로 채운다. 팀 계정과 코치(user-report/accounts.tsv의 internal)는 건너뛴다.
결과는 work/user-mail/<날짜>-batch<번호>-member<회원번호>.html(권한 600)이고, 브라우저에서 전체를 복사해 Gmail 본문에 붙여 넣는다.
"""
import argparse
import collections
import csv
import datetime as dt
import html
import io
import os
import subprocess
import sys
from string import Template

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import run_sql  # noqa: E402  ssh 명령(운영 앱 서버 주소)은 run_sql.py 값을 그대로 쓴다

KOREAN_COUNT = {1: "한 개는", 2: "두 개는", 3: "세 개는", 4: "네 개는", 5: "다섯 개는", 6: "여섯 개는", 7: "일곱 개는", 8: "여덟 개는", 9: "아홉 개는", 10: "열 개는"}


def read_rows(batch, cnf):
    sql = f"SET @batch = {int(batch)};\n" + open(os.path.join(HERE, "sql", "converted_shares.sql"), encoding="utf-8").read()
    cmd = run_sql.SSH + [f"mysql --defaults-extra-file={cnf} --ssl --default-character-set=utf8mb4 --batch"]
    out = subprocess.run(cmd, input=sql, capture_output=True, text=True, check=True).stdout
    return list(csv.DictReader(io.StringIO(out), delimiter="\t"))


def internal_members():
    path = os.path.join(ROOT, "user-report", "accounts.tsv")
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        return {r["member_id"] for r in csv.DictReader(f, delimiter="\t") if r["kind"] == "internal"}


def short_category(category):
    last = category.split(" > ")[-1] if category else "장소"
    return last.replace(",", ", ")


def share_line(total, first_day, last_day):
    if first_day and first_day == last_day:
        d = dt.date.fromisoformat(first_day)
        return f"{d.month}월 {d.day}일 하루에만 릴스를 {total}개나 공유해 주셨어요." if total > 1 else f"{d.month}월 {d.day}일에 여기담으로 릴스를 공유해 주셨어요."
    if total >= 5:
        return f"지금까지 여기담으로 릴스를 {total}개나 공유해 주셨어요."
    return "여기담으로 릴스를 공유해 주셔서 정말 반가웠어요."


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--batch", type=int, required=True, help="mg_batch 번호(예: 11)")
    p.add_argument("--name", action="append", default=[], help="회원번호=받는 사람 이름(여러 번 줄 수 있다)")
    p.add_argument("--member", action="append", default=[], help="이 회원만 만든다(여러 번 줄 수 있다)")
    p.add_argument("--include-internal", action="store_true", help="팀 계정과 코치도 만든다")
    p.add_argument("--cnf", default="$HOME/yeogidam-migration/my.cnf", help="운영 앱 서버 쪽 접속 파일 경로")
    p.add_argument("--list", action="store_true", help="회원과 게시물만 보여 주고 파일은 만들지 않는다")
    p.add_argument("--open", action="store_true", help="만든 파일을 브라우저로 연다")
    args = p.parse_args()

    names = dict(item.split("=", 1) for item in args.name)
    rows = read_rows(args.batch, args.cnf)
    if not rows:
        raise SystemExit(f"batch {args.batch}에서 성공으로 바뀐 공유가 없습니다.")
    skip = set() if args.include_internal else internal_members()
    by_member = collections.OrderedDict()
    for r in rows:
        by_member.setdefault(r["member_id"], []).append(r)

    template = Template(open(os.path.join(HERE, "template.html"), encoding="utf-8").read())
    card = Template(open(os.path.join(HERE, "card.html"), encoding="utf-8").read())
    out_dir = os.path.join(ROOT, "work", "user-mail")
    os.makedirs(out_dir, exist_ok=True)
    today = dt.date.today().strftime("%Y%m%d")
    for member, rs in by_member.items():
        shortcodes = list(dict.fromkeys(r["media_shortcode"] for r in rs))
        if args.member and member not in args.member:
            continue
        if member in skip:
            print(f"건너뜀: 회원 {member}은 팀 계정이나 코치입니다(게시물 {len(shortcodes)}개).")
            continue
        print(f"회원 {member}: 게시물 {len(shortcodes)}개 " + ", ".join(f"{r['media_shortcode']}({r['place_name']})" for r in rs))
        if args.list:
            continue
        seen = set()
        cards = []
        for r in rs:
            key = (r["media_shortcode"], r["kakao_place_id"])
            if key in seen:
                continue
            seen.add(key)
            cards.append(card.substitute(category=html.escape(short_category(r["category"])), place_name=html.escape(r["place_name"]),
                                         address=html.escape(r["address"]), shortcode=html.escape(r["media_shortcode"])))
        n = len(shortcodes)
        name = names.get(member, "회원")
        subject = f"[여기담] 공유해 주신 릴스 {n}개의 장소를 찾아 보관함에 담아 두었어요"
        page = template.substitute(subject=html.escape(subject), name=html.escape(name), fixed_count=n,
                                   fixed_count_word=KOREAN_COUNT.get(n, f"{n}개는"),
                                   share_line=html.escape(share_line(int(rs[0]["member_shares"]), rs[0]["member_first_day"], rs[0]["member_last_day"])),
                                   cards="\n".join(cards))
        path = os.path.join(out_dir, f"{today}-batch{args.batch}-member{member}.html")
        with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(page)
        print(f"  제목: {subject}")
        print(f"  파일: {os.path.relpath(path, ROOT)}" + ("" if member in names else "  (이름을 넘기지 않아 「회원님」으로 채웠습니다)"))
        if args.open:
            subprocess.run(["open", path], check=False)


if __name__ == "__main__":
    main()
