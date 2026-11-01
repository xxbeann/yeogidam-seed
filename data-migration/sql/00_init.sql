-- 작업용 DB({{STAGE}})에 실행 기록 표와 대응 표를 만든다. 여러 번 돌려도 이미 있는 표는 그대로 둔다.
-- 대응 표(map_*)는 원본 행이 운영의 어느 행이 됐는지와 data migration이 새로 넣었는지(inserted)를 남긴다.
-- 되돌리기는 inserted = 1인 행만 지우고, 보충 실행은 대응 표로 새 행과 바뀐 행을 가른다.
-- snap은 data migration이 마지막으로 쓴 값의 해시다. 운영 행의 지금 값이 snap과 다르면 2.0.0 사용자가 바꾼 것으로 보고 건드리지 않는다.
SET NAMES utf8mb4;
CREATE DATABASE IF NOT EXISTS {{STAGE}} CHARACTER SET utf8mb4 COLLATE {{COLLATION}};
USE {{STAGE}};

CREATE TABLE IF NOT EXISTS mg_batch
(
    id              INT          NOT NULL AUTO_INCREMENT PRIMARY KEY,
    kind            VARCHAR(10)  NOT NULL,
    final           TINYINT      NOT NULL,
    export_stamp    VARCHAR(40),
    seed_commit     VARCHAR(64),
    read_started_at DATETIME(6),
    started_at      DATETIME(6)  NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    finished_at     DATETIME(6),
    rolled_back_at  DATETIME(6),
    note            TEXT
);

CREATE TABLE IF NOT EXISTS mg_wipe
(
    id                  INT         NOT NULL AUTO_INCREMENT PRIMARY KEY,
    taken_at            DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    old_max_member_id   BIGINT,
    member_auto_inc_to  BIGINT
);

CREATE TABLE IF NOT EXISTS map_member
(
    src_user_id CHAR(36)  NOT NULL PRIMARY KEY,
    member_id   BIGINT    NOT NULL,
    inserted    TINYINT   NOT NULL,
    batch_id    INT       NOT NULL,
    snap        CHAR(64),
    gone        TINYINT   NOT NULL DEFAULT 0,
    KEY (member_id)
);

CREATE TABLE IF NOT EXISTS map_identity_extra
(
    src_user_id CHAR(36)     NOT NULL,
    provider    VARCHAR(20)  NOT NULL,
    provider_id VARCHAR(255) NOT NULL,
    member_id   BIGINT       NOT NULL,
    batch_id    INT          NOT NULL,
    PRIMARY KEY (src_user_id, provider)
);

CREATE TABLE IF NOT EXISTS map_place
(
    kakao_place_id VARCHAR(64) NOT NULL PRIMARY KEY,
    place_id       BIGINT      NOT NULL,
    inserted       TINYINT     NOT NULL,
    batch_id       INT         NOT NULL,
    snap           CHAR(64),
    gone           TINYINT     NOT NULL DEFAULT 0,
    KEY (place_id)
);

CREATE TABLE IF NOT EXISTS map_media
(
    shortcode VARCHAR(64) NOT NULL PRIMARY KEY,
    media_id  BIGINT      NOT NULL,
    inserted  TINYINT     NOT NULL,
    batch_id  INT         NOT NULL,
    snap      CHAR(64),
    gone      TINYINT     NOT NULL DEFAULT 0,
    KEY (media_id)
);

CREATE TABLE IF NOT EXISTS map_media_place
(
    media_id BIGINT NOT NULL,
    place_id BIGINT NOT NULL,
    row_id   BIGINT NOT NULL,
    batch_id INT    NOT NULL,
    PRIMARY KEY (media_id, place_id)
);

CREATE TABLE IF NOT EXISTS map_share
(
    src_reel_id     CHAR(36) NOT NULL PRIMARY KEY,
    shared_media_id BIGINT   NOT NULL,
    batch_id        INT      NOT NULL,
    snap            CHAR(64),
    gone            TINYINT  NOT NULL DEFAULT 0,
    KEY (shared_media_id)
);

CREATE TABLE IF NOT EXISTS map_saved
(
    src_user_id    CHAR(36)    NOT NULL,
    kakao_place_id VARCHAR(64) NOT NULL,
    saved_place_id BIGINT      NOT NULL,
    inserted       TINYINT     NOT NULL,
    batch_id       INT         NOT NULL,
    snap           CHAR(64),
    gone           TINYINT     NOT NULL DEFAULT 0,
    PRIMARY KEY (src_user_id, kakao_place_id),
    KEY (saved_place_id)
);

CREATE TABLE IF NOT EXISTS map_link
(
    saved_place_id  BIGINT NOT NULL,
    shared_media_id BIGINT NOT NULL,
    row_id          BIGINT NOT NULL,
    batch_id        INT    NOT NULL,
    PRIMARY KEY (saved_place_id, shared_media_id)
);

CREATE TABLE IF NOT EXISTS map_report
(
    src_reel_id CHAR(36) NOT NULL PRIMARY KEY,
    report_id   BIGINT   NOT NULL,
    batch_id    INT      NOT NULL
);
