-- 이 파일은 PostgreSQL 컨테이너가 처음으로 빈 볼륨에 DB를 만들 때 실행한다.
-- app.py는 기념품 한 개를 건넬 때마다 이 표에 한 줄을 쓴다.
CREATE TABLE IF NOT EXISTS pickups (
    -- 티켓 번호를 기본 키로 두어 같은 표로 두 번 기록하는 것을 막는다.
    ticket varchar(12) PRIMARY KEY,
    -- 직원이 시각을 입력하지 않아도 DB가 기록 시각을 채운다.
    picked_at timestamptz NOT NULL DEFAULT now()
);