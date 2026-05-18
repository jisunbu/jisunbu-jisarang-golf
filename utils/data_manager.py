"""데이터 관리 모듈 - Excel 파일 I/O, 설정 관리, 페어링 매트릭스"""

import sys
import pandas as pd
from pathlib import Path
from collections import defaultdict

COLUMNS = [
    "member_id", "name", "birth_year",
    "handicap_2025", "handicap_2026",
    "phone", "company", "member_type", "notes",
]


def _get_app_dir() -> Path:
    """EXE 실행 시 exe가 있는 디렉토리, 개발 시 프로젝트 루트."""
    if getattr(sys, "_MEIPASS", None):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _get_bundle_dir() -> Path:
    """PyInstaller 번들 디렉토리 (코드/폰트 등 읽기전용 리소스)."""
    if getattr(sys, "_MEIPASS", None):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


APP_DIR = _get_app_dir()
BUNDLE_DIR = _get_bundle_dir()
DATA_DIR = APP_DIR / "data"
MEMBERS_XLSX = DATA_DIR / "members.xlsx"
MEMBERS_CSV = DATA_DIR / "members.csv"  # 하위 호환
ROUNDS_DIR = DATA_DIR / "rounds"
FONTS_DIR = BUNDLE_DIR / "fonts"


def _fix_types(df: pd.DataFrame) -> pd.DataFrame:
    """DataFrame 타입 보정."""
    if df.empty:
        return df
    df["member_id"] = df["member_id"].astype(int)
    df["birth_year"] = df["birth_year"].astype(int)
    for col in ("phone", "company", "notes", "member_type"):
        if col in df.columns:
            df[col] = df[col].astype(str).replace("nan", "")
    return df


def load_members() -> pd.DataFrame:
    """회원 마스터 데이터 로드 (Excel 우선, CSV 폴백)."""
    if MEMBERS_XLSX.exists():
        df = pd.read_excel(MEMBERS_XLSX, sheet_name="회원목록", engine="openpyxl")
        return _fix_types(df)
    if MEMBERS_CSV.exists():
        df = pd.read_csv(MEMBERS_CSV, encoding="utf-8-sig")
        df = _fix_types(df)
        # 자동 마이그레이션
        save_members(df)
        return df
    return pd.DataFrame(columns=COLUMNS)


def save_members(df: pd.DataFrame) -> None:
    """회원 데이터를 Excel로 저장 (설정 시트 보존)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    config_df = None
    if MEMBERS_XLSX.exists():
        try:
            config_df = pd.read_excel(
                MEMBERS_XLSX, sheet_name="설정", engine="openpyxl"
            )
        except (ValueError, KeyError):
            pass

    with pd.ExcelWriter(MEMBERS_XLSX, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="회원목록", index=False)
        if config_df is not None:
            config_df.to_excel(writer, sheet_name="설정", index=False)
        else:
            # 기본 설정 시트 생성
            default_config = _default_config()
            cfg_df = pd.DataFrame(
                list(default_config.items()), columns=["key", "value"]
            )
            cfg_df.to_excel(writer, sheet_name="설정", index=False)


def is_new_member(row: pd.Series) -> bool:
    """신규회원 여부 (2025 핸디캡 없으면 신규)."""
    return pd.isna(row.get("handicap_2025"))


# --- 설정 관리 ---

def _default_config() -> dict[str, str]:
    return {
        "president_name": "박관호",
        "president_phone": "010-9828-8055",
        "secretary_name": "윤순철",
        "secretary_phone": "010-4588-4249",
        "fax_number": "055-380-7123",
        "cc_name": "동부산컨트리클럽",
    }


def load_config() -> dict[str, str]:
    """설정 시트에서 key-value 로드."""
    defaults = _default_config()
    if not MEMBERS_XLSX.exists():
        return defaults
    try:
        df = pd.read_excel(MEMBERS_XLSX, sheet_name="설정", engine="openpyxl")
        config = dict(zip(df["key"].astype(str), df["value"].astype(str)))
        for k, v in defaults.items():
            config.setdefault(k, v)
        return config
    except (ValueError, KeyError):
        return defaults


def save_config(config: dict[str, str]) -> None:
    """설정을 Excel 설정 시트에 저장 (회원목록 보존)."""
    cfg_df = pd.DataFrame(list(config.items()), columns=["key", "value"])
    if MEMBERS_XLSX.exists():
        try:
            members_df = pd.read_excel(
                MEMBERS_XLSX, sheet_name="회원목록", engine="openpyxl"
            )
        except (ValueError, KeyError):
            members_df = pd.DataFrame(columns=COLUMNS)
        with pd.ExcelWriter(MEMBERS_XLSX, engine="openpyxl") as writer:
            members_df.to_excel(writer, sheet_name="회원목록", index=False)
            cfg_df.to_excel(writer, sheet_name="설정", index=False)


# --- 라운딩 이력 ---

def load_round_history() -> list[pd.DataFrame]:
    """모든 라운딩 이력 로드 (xlsx + csv 모두 지원)."""
    if not ROUNDS_DIR.exists():
        return []
    dfs = []
    # Excel 파일 먼저
    for f in sorted(ROUNDS_DIR.glob("*_round.xlsx")):
        try:
            dfs.append(pd.read_excel(f, engine="openpyxl"))
        except Exception:
            continue
    # CSV 파일 (하위 호환)
    for f in sorted(ROUNDS_DIR.glob("*_round.csv")):
        try:
            dfs.append(pd.read_csv(f, encoding="utf-8-sig"))
        except Exception:
            continue
    return dfs


def save_round_result(df: pd.DataFrame, round_date: str) -> Path:
    """라운딩 결과를 Excel로 저장."""
    ROUNDS_DIR.mkdir(parents=True, exist_ok=True)
    date_parts = round_date.replace("-", "_")[:7]
    filename = f"{date_parts}_round.xlsx"
    filepath = ROUNDS_DIR / filename
    df.to_excel(filepath, sheet_name="조편성결과", index=False, engine="openpyxl")
    return filepath


def get_pairing_matrix(
    participant_ids: list[int] | None = None,
) -> dict[tuple[int, int], int]:
    """페어링 빈도 매트릭스 구성."""
    pair_counts: dict[tuple[int, int], int] = defaultdict(int)
    for df in load_round_history():
        if "member_id" not in df.columns or "group_no" not in df.columns:
            continue
        group_keys = ["group_no"]
        if "round_date" in df.columns:
            group_keys = ["round_date", "group_no"]
        for _, group_df in df.groupby(group_keys):
            member_ids = sorted(group_df["member_id"].astype(int).tolist())
            for i in range(len(member_ids)):
                for j in range(i + 1, len(member_ids)):
                    pair = (member_ids[i], member_ids[j])
                    if participant_ids is None or (
                        pair[0] in participant_ids and pair[1] in participant_ids
                    ):
                        pair_counts[pair] += 1
    return dict(pair_counts)


def get_round_dates() -> list[str]:
    """저장된 라운딩 날짜 목록."""
    dates = []
    for df in load_round_history():
        if "round_date" in df.columns:
            dates.extend(df["round_date"].unique().tolist())
    return sorted(set(dates))


def delete_round_by_date(round_date: str) -> bool:
    """특정 날짜의 라운딩 이력 삭제. 성공 시 True 반환."""
    if not ROUNDS_DIR.exists():
        return False
    deleted = False
    for pattern in ("*_round.xlsx", "*_round.csv"):
        for f in list(ROUNDS_DIR.glob(pattern)):
            try:
                if f.suffix == ".xlsx":
                    df = pd.read_excel(f, engine="openpyxl")
                else:
                    df = pd.read_csv(f, encoding="utf-8-sig")
                if "round_date" not in df.columns:
                    continue
                if round_date not in df["round_date"].values:
                    continue
                remaining = df[df["round_date"] != round_date]
                if remaining.empty:
                    f.unlink()
                else:
                    if f.suffix == ".xlsx":
                        remaining.to_excel(
                            f, sheet_name="조편성결과",
                            index=False, engine="openpyxl",
                        )
                    else:
                        remaining.to_csv(f, index=False, encoding="utf-8-sig")
                deleted = True
            except Exception:
                continue
    return deleted


def migrate_all() -> None:
    """기존 CSV 파일을 Excel로 일괄 마이그레이션."""
    # 회원 데이터는 load_members()에서 자동 처리
    if MEMBERS_CSV.exists() and not MEMBERS_XLSX.exists():
        load_members()  # CSV 읽고 Excel로 저장

    # 라운딩 이력 마이그레이션
    if not ROUNDS_DIR.exists():
        return
    for csv_file in sorted(ROUNDS_DIR.glob("*_round.csv")):
        xlsx_file = csv_file.with_suffix(".xlsx")
        if not xlsx_file.exists():
            try:
                df = pd.read_csv(csv_file, encoding="utf-8-sig")
                df.to_excel(
                    xlsx_file, sheet_name="조편성결과",
                    index=False, engine="openpyxl",
                )
            except Exception:
                continue
