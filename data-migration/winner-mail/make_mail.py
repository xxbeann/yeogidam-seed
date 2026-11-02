"""오픈 이벤트 스타벅스 기프티콘 당첨자에게 보낼 안내 메일 HTML을 회원마다 만들고, 메일은 보내지 않는다.
금액은 순위마다 달라서(1, 2위 1만 원, 3위부터 5위 5천 원) 회원마다 --amount 회원번호=원으로 꼭 넘긴다.

data-migration/에서 아래처럼 돌린다.
  python3 winner-mail/make_mail.py --member <회원번호> --name <회원번호>=<이름> --amount <회원번호>=10000 --open
  python3 winner-mail/make_mail.py --member <회원번호> --member <회원번호> --amount <회원번호>=5000 --amount <회원번호>=5000 --reply-by 2026-11-09

DB와 서버에 붙지 않고 회원 정보도 읽지 않는다. 받는 사람 이름은 --name 회원번호=이름으로 넘기고, 넘기지 않으면 「회원」으로 채운다.
--reply-by를 주면 DM과 메일 답장에 함께 걸리는 기한 문장을 넣고, 주지 않으면 template.html에서 <!-- reply-by -->로 감싼 문장을 뺀다.
만든 메일은 work/winner-mail/<날짜>-member<회원번호>.html에 권한 600으로 쓰고, 정콩이 브라우저에서 전체를 복사해 Gmail 본문에 붙여 넣는다.
"""
import argparse
import datetime as dt
import html
import os
import re
import subprocess
from string import Template

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SUBJECT = "[여기담] 오픈 이벤트 스타벅스 기프티콘에 당첨되셨어요"
WEEKDAYS = "월화수목금토일"
REPLY_BY_BLOCK = re.compile(r"<!-- reply-by -->(.*?)<!-- /reply-by -->", re.S)


def korean_date(value):
    """2026-11-09를 「11월 9일(월)」 꼴로 바꾼다."""
    try:
        d = dt.datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        raise SystemExit(f"--reply-by는 YYYY-MM-DD 꼴로 적어 주세요(받은 값 {value}).")
    return f"{d.month}월 {d.day}일({WEEKDAYS[d.weekday()]})"


def korean_won(won):
    """10000을 「1만 원」, 5000을 「5천 원」 꼴로 바꾼다."""
    if won % 10000 == 0:
        return f"{won // 10000}만 원"
    if won < 10000 and won % 1000 == 0:
        return f"{won // 1000}천 원"
    return f"{won:,}원"


def parse_amounts(items, members):
    amounts = {}
    for item in items:
        member, sep, won = (part.strip() for part in item.partition("="))
        if not sep or not re.fullmatch(r"[0-9]+", won) or int(won) <= 0:
            raise SystemExit(f"--amount는 회원번호=원 꼴로 적어 주세요(예: 1173=10000, 받은 값 {item}).")
        if member not in members:
            raise SystemExit(f"--member에 없는 회원번호를 --amount에 적었습니다(회원번호 {member}).")
        amounts[member] = korean_won(int(won))
    missing = [m for m in members if m not in amounts]
    if missing:
        raise SystemExit(f"금액을 넘기지 않은 회원이 있습니다: {', '.join(missing)}. --amount 회원번호=원을 회원마다 적어 주세요.")
    return amounts


def parse_names(items, members):
    names = {}
    for item in items:
        member, sep, name = (part.strip() for part in item.partition("="))
        if not sep or not name:
            raise SystemExit(f"--name은 회원번호=이름 꼴로 적어 주세요(받은 값 {item}).")
        if member not in members:
            raise SystemExit(f"--member에 없는 회원번호를 --name에 적었습니다(회원번호 {member}).")
        names[member] = name
    return names


def main():
    p = argparse.ArgumentParser(description="오픈 이벤트 당첨 안내 메일 HTML을 회원마다 만든다")
    p.add_argument("--member", action="append", required=True, help="메일을 만들 당첨자 회원번호(여러 번 줄 수 있다)")
    p.add_argument("--name", action="append", default=[], help="회원번호=받는 사람 이름(여러 번 줄 수 있다)")
    p.add_argument("--amount", action="append", default=[], help="회원번호=기프티콘 금액(원), 회원마다 꼭 적는다(예: 1173=10000)")
    p.add_argument("--reply-by", help="DM과 메일 답장을 받는 기한(YYYY-MM-DD), 주지 않으면 기한 문장을 넣지 않는다")
    p.add_argument("--open", action="store_true", help="만든 파일을 브라우저로 연다")
    args = p.parse_args()

    members = list(dict.fromkeys(m.strip() for m in args.member))
    for m in members:
        if not re.fullmatch(r"[0-9]+", m):
            raise SystemExit(f"--member에는 회원번호를 숫자로 적어 주세요(받은 값 {m}).")
    names = parse_names(args.name, members)
    amounts = parse_amounts(args.amount, members)
    reply_by = korean_date(args.reply_by) if args.reply_by else ""

    source = open(os.path.join(HERE, "template.html"), encoding="utf-8").read()
    template = Template(REPLY_BY_BLOCK.sub(r"\1" if reply_by else "", source))
    out_dir = os.path.join(ROOT, "work", "winner-mail")
    os.makedirs(out_dir, exist_ok=True)
    today = dt.date.today().strftime("%Y%m%d")
    for member in members:
        name = names.get(member, "회원")
        page = template.substitute(subject=html.escape(SUBJECT), name=html.escape(name), amount=html.escape(amounts[member]), reply_by=html.escape(reply_by))
        path = os.path.join(out_dir, f"{today}-member{member}.html")
        with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            f.write(page)
        print(f"회원 {member}: 스타벅스 {amounts[member]}, " + (f"DM과 메일 답장 기한 {reply_by}" if reply_by else "기한 문장 없음"))
        print(f"  제목: {SUBJECT}")
        print(f"  파일: {os.path.relpath(path, ROOT)}" + ("" if member in names else "  (이름을 넘기지 않아 「회원님」으로 채웠습니다)"))
        if args.open:
            subprocess.run(["open", path], check=False)


if __name__ == "__main__":
    main()
