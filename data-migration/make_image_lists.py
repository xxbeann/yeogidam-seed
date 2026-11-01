"""이미지를 받을 대상 목록을 만든다.

사용(data-migration/에서):
  python3 make_image_lists.py [--seed-dir ../seed] [--project-ref hbbrgudsbvnwuylxqlta]

만드는 파일(work/lists/, 커밋하지 않음)
  instagram_shortcodes.txt  실사용자가 공유했고 시드 파일에 없는 게시물의 shortcode
  kakao_place_ids.txt       시드 장소, 그리고 실사용자의 보관함과 공유와 공유한 게시물의 추출 결과에 나온 장소의 카카오 id

Supabase는 읽기만 한다. 목록에는 shortcode와 카카오 id만 남기고 회원 정보는 남기지 않는다.
시드 계정 id는 시드 파일의 seed_user_id에서 읽는다.
"""
import argparse
import glob
import json
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(ROOT, "work")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def read_seed(seed_dir):
    files = sorted(glob.glob(os.path.join(seed_dir, "zones", "*", "rounds", "*", "seed_data.json")))
    shortcodes, kakao_ids, seed_user_ids = set(), set(), set()
    for path in files:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        seed_user_ids.add(data["seed_user_id"])
        kakao_ids.update(place["kakao_place_id"] for place in data["places"])
        for reel in data["reels"]:
            shortcodes.add(reel["shortcode"])
            kakao_ids.update(reel["kakao_place_ids"])
    return files, shortcodes, kakao_ids, seed_user_ids


def query_supabase(project_ref, sql):
    workdir = os.path.join(WORK, "supabase")
    if not os.path.exists(os.path.join(workdir, "supabase", "config.toml")):
        os.makedirs(workdir, exist_ok=True)
        subprocess.run(["supabase", "init", "--yes"], cwd=workdir, check=True, capture_output=True)
    result = subprocess.run(
        ["supabase", "db", "query", "--linked", "--project-ref", project_ref, sql],
        cwd=workdir, check=True, capture_output=True, text=True,
    )
    return json.loads(result.stdout)["rows"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed-dir", default=os.path.join(ROOT, "..", "seed"))
    parser.add_argument("--project-ref", default="hbbrgudsbvnwuylxqlta")
    args = parser.parse_args()

    files, seed_shortcodes, seed_kakao_ids, seed_user_ids = read_seed(args.seed_dir)
    if not seed_user_ids or not all(UUID.match(user_id) for user_id in seed_user_ids):
        raise SystemExit(f"시드 계정 id를 읽지 못했습니다: {seed_user_ids}")
    excluded = ", ".join(f"'{user_id}'" for user_id in sorted(seed_user_ids))

    real_shortcodes = {row["sc"] for row in query_supabase(args.project_ref, f"""
        select distinct instagram_shortcode as sc
        from reels
        where user_id not in ({excluded}) and instagram_shortcode is not null
    """)}
    real_kakao_ids = {row["k"] for row in query_supabase(args.project_ref, f"""
        with real_reels as (
            select id, instagram_shortcode from reels where user_id not in ({excluded})
        )
        select p.kakao_place_id as k
        from saved_places s join places p on p.id = s.place_id
        where s.user_id not in ({excluded})
        union
        select p.kakao_place_id
        from reel_places rp join real_reels r on r.id = rp.reel_id join places p on p.id = rp.place_id
        union
        select p.kakao_place_id
        from reel_extractions e
        join reel_extraction_places ep on ep.extraction_id = e.id
        join places p on p.id = ep.place_id
        where e.instagram_shortcode in (select instagram_shortcode from real_reels)
    """) if row["k"]}

    instagram = sorted(real_shortcodes - seed_shortcodes)
    kakao = sorted(seed_kakao_ids | real_kakao_ids)
    lists = os.path.join(WORK, "lists")
    os.makedirs(lists, exist_ok=True)
    with open(os.path.join(lists, "instagram_shortcodes.txt"), "w") as f:
        f.write("\n".join(instagram) + "\n")
    with open(os.path.join(lists, "kakao_place_ids.txt"), "w") as f:
        f.write("\n".join(kakao) + "\n")

    print(f"시드 회차 파일 {len(files)}개: 게시물 {len(seed_shortcodes)}, 장소 {len(seed_kakao_ids)}")
    print(f"실사용자 공유 게시물 {len(real_shortcodes)}개 중 시드에 없는 게시물 {len(instagram)}개")
    print(f"카카오 사진 대상 {len(kakao)}곳(시드 {len(seed_kakao_ids)}, 시드에 없는 실사용자 쪽 {len(real_kakao_ids - seed_kakao_ids)})")


if __name__ == "__main__":
    main()
