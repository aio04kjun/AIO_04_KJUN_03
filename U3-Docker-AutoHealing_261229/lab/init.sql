-- 이 파일은 PostgreSQL 컨테이너가 처음으로 빈 볼륨에 DB를 만들 때 실행한다.
-- app.py는 기념품 한 개를 건넬 때마다 이 표에 한 줄을 쓴다.
CREATE TABLE IF NOT EXISTS pickups (
    -- 티켓 번호를 기본 키로 정하면 같은 번호를 두 번 저장할 수 없다.
    ticket varchar(12) PRIMARY KEY,
    -- 티켓 번호를 저장할 때 PostgreSQL이 그때 시간을 함께 적는다.
    picked_at timestamptz NOT NULL DEFAULT now()
);