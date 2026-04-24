import sys
import os
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context

# [1] 경로 강제 주입: 파이썬이 database.py를 찾지 못하는 문제를 해결합니다.
# 다영 님의 실제 작업 폴더와 상위 폴더를 모두 탐색 경로에 넣습니다.
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
rpa_root = r"C:\Users\류다희"

for path in [rpa_root, parent_dir, os.getcwd()]:
    if path not in sys.path:
        sys.path.insert(0, path)

# [2] 모델 설계도 가져오기: database.py 파일에서 Base 클래스를 불러옵니다.
try:
    from database import Base
    print("✅ database 모듈을 성공적으로 불러왔습니다.")
except ImportError as e:
    print(f"❌ 에러 발생: {e}")
    print(f"현재 탐색 경로(sys.path): {sys.path}")
    raise e

# Alembic 설정 객체
config = context.config

# 로깅 설정
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# [3] 핵심 연결: Alembic이 내 테이블 설계도(Metadata)를 볼 수 있게 합니다.
target_metadata = Base.metadata

def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    # alembic.ini에 설정된 sqlalchemy.url 정보를 사용합니다.
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, 
            target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()