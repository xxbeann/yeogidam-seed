# 실패 게시물 처리 결과 안내 메일

운영 실패 게시물을 seed-data 결과로 채운 뒤(README 「운영 실패 게시물 바꾸기와 잘못 붙은 장소 빼기」), 공유했던 회원에게 보낼 안내 메일을 만든다. batch 번호를 주면 그 batch가 실패에서 성공으로 바꾼 공유를 회원마다 묶어, 찾은 장소 카드가 들어간 HTML 메일을 만든다. 메일은 보내지 않고, 정콩이 Gmail에 붙여 넣어 직접 보낸다.

2026-10-29 batch 11 뒤 회원 한 명에게 보낸 메일을 템플릿으로 만들었다.

## 만들기

data-migration/에서 운영 RDS를 읽기만 한다. 운영 앱 서버에 ssh가 되어야 하고(2026-12-19 서버 이전 뒤에는 어디서나 된다), 서버에 접속 파일 `~/yeogidam-migration/my.cnf`가 있어야 한다.

```bash
python3 user-mail/make_mail.py --batch 11 --list                       # 회원과 게시물만 본다
python3 user-mail/make_mail.py --batch 11 --name <회원번호>=<이름> --open     # 메일을 만들고 브라우저로 연다
```

- `--name 회원번호=이름`으로 받는 사람 이름을 넘긴다. 스크립트는 닉네임과 이메일을 읽지 않으므로, 넘기지 않으면 「회원님」으로 채운다.
- 팀 계정과 코치(`user-report/accounts.tsv`의 internal)는 건너뛴다. 넣으려면 `--include-internal`을 붙인다.
- 한 회원만 만들려면 `--member 1169`를 붙인다.
- 결과는 `work/user-mail/<날짜>-batch<번호>-member<회원번호>.html`(권한 600)이다. `work/`는 커밋하지 않는다.

## 보내기

1. 만든 파일을 브라우저로 열고 `Cmd + A`, `Cmd + C`로 복사한다.
2. Gmail 새 메일 본문에 붙여 넣는다. 스크립트가 찍은 제목을 넣는다.
3. 받는 주소는 정콩이 회원 정보에서 직접 찾는다. 이메일 조회는 개인 정보라 Claude 세션이 하지 않는다.

## 주의

- **카카오 로그인 회원의 `@kakao.com` 주소:** 카카오 계정 아이디일 뿐이라서 카카오메일을 켜지 않은 회원은 메일을 받지 못하고, `550 5.2.1 Mailbox is inactive`로 반송된다(2026-10-29 첫 메일이 이렇게 돌아왔다). 반송되면 장소는 이미 보관함에 들어가 있으므로 앱에서 확인할 수 있고, 다른 연락 경로는 정콩이 정한다.
- 이메일, 닉네임은 저장소, 메모리, 다른 세션 메시지에 남기지 않는다.
- 메일에 넣는 장소와 주소는 운영 `places` 값이다. 보내기 전에 카드의 가게 이름과 릴스 링크를 한 번 훑어본다.

## 파일

| 파일 | 하는 일 |
|---|---|
| `make_mail.py` | batch가 바꾼 공유를 읽어 회원마다 메일 HTML을 만든다 |
| `sql/converted_shares.sql` | `mg_conv_share`(batch가 바꾼 공유)와 게시물의 장소를 읽는다. 앞에 `SET @batch = <번호>;`가 붙는다 |
| `template.html` | 메일 틀이다. `${subject}`, `${name}`, `${share_line}`, `${fixed_count}`, `${fixed_count_word}`, `${cards}`를 채운다 |
| `card.html` | 장소 카드 하나다. `${category}`, `${place_name}`, `${address}`, `${shortcode}`를 채운다 |

문구를 바꿀 때는 `template.html`에서 고치고, 한국어 문장은 writing 검증기로 확인한다. 색은 랜딩 페이지와 같은 `#4a5bd6`, `#dbe0f9`, `#f3f4fb`이고, 앱 아이콘은 랜딩 주소의 `assets/app-icon.png`를 불러온다. Gmail은 `<style>` 블록을 지우므로 꾸밈은 모두 태그 안 `style`로 둔다.
