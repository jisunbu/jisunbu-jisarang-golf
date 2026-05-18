"""자동 조편성 알고리즘 - 다목적 비용함수 기반 최적화 (이벤트 옵션 지원)"""

import random
import copy
from dataclasses import dataclass, field
from statistics import mean, stdev, median


@dataclass
class Participant:
    member_id: int
    name: str
    handicap: float
    is_new: bool  # 2025 핸디캡 없는 회원 = 신규
    birth_year: int = 0


@dataclass
class GroupSlot:
    group_no: int       # 1, 2, 3, (4)
    course: str         # "HILL", "LAKE", "VALLEY"
    tee_time: str       # "07:30" 등


# --- 이벤트 프로필 ---

EVENT_PROFILES = {
    "standard": {
        "handicap_balance": 30.0, "pairing_diversity": 40.0,
        "handicap_spread": 15.0, "new_member_dist": 15.0,
    },
    "handicap_similar": {
        "handicap_similarity": 50.0, "pairing_diversity": 30.0,
        "new_member_dist": 20.0,
    },
    "ob_yb_match": {
        "age_balance": 50.0, "handicap_balance": 25.0,
        "pairing_diversity": 25.0,
    },
    "age_group": {
        "age_similarity": 50.0, "handicap_balance": 25.0,
        "pairing_diversity": 25.0,
    },
    "shin_perio": {
        "handicap_spread_max": 50.0, "pairing_diversity": 30.0,
        "new_member_dist": 20.0,
    },
}

EVENT_LABELS = {
    "standard": "일반라운딩",
    "handicap_similar": "핸디유사 조편성",
    "ob_yb_match": "OB/YB 대항전",
    "age_group": "년령대별 조편성",
    "shin_perio": "신페리오",
}

# 비용함수 가중치 기본값 (일반라운딩)
DEFAULT_WEIGHTS = EVENT_PROFILES["standard"]


# --- 기존 비용 함수 ---

def _handicap_balance_cost(groups: list[list[Participant]]) -> float:
    """조별 평균 핸디캡 차이 비용. 0=완벽 균형, 1=최대 불균형."""
    averages = [mean(p.handicap for p in g) for g in groups if g]
    if not averages:
        return 0.0
    overall_avg = mean(averages)
    if overall_avg == 0:
        return 0.0
    variance = sum((a - overall_avg) ** 2 for a in averages) / len(averages)
    return min(variance / 100.0, 1.0)


def _pairing_diversity_cost(
    groups: list[list[Participant]],
    history: dict[tuple[int, int], int],
) -> float:
    """과거 동반 횟수를 제곱 페널티. 자주 같은 조일수록 높은 비용."""
    total = 0.0
    n_pairs = 0
    for group in groups:
        ids = sorted(p.member_id for p in group)
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                pair = (ids[i], ids[j])
                count = history.get(pair, 0)
                total += count ** 2
                n_pairs += 1
    if n_pairs == 0:
        return 0.0
    return total / n_pairs


def _handicap_spread_cost(groups: list[list[Participant]]) -> float:
    """조 내 핸디 분포(표준편차)가 조간 균등한지 평가."""
    spreads = []
    for g in groups:
        if len(g) > 1:
            spreads.append(stdev(p.handicap for p in g))
        else:
            spreads.append(0.0)
    if not spreads:
        return 0.0
    avg_spread = mean(spreads)
    if avg_spread == 0:
        return 0.0
    variance = sum((s - avg_spread) ** 2 for s in spreads) / len(spreads)
    return min(variance / 50.0, 1.0)


def _new_member_distribution_cost(groups: list[list[Participant]]) -> float:
    """신규회원이 특정 조에 집중되지 않도록."""
    new_counts = [sum(1 for p in g if p.is_new) for g in groups]
    total_new = sum(new_counts)
    if total_new <= 1:
        return 0.0
    ideal = total_new / len(groups)
    deviation = sum((c - ideal) ** 2 for c in new_counts)
    return deviation / total_new


# --- 이벤트 비용 함수 ---

def _handicap_similarity_cost(groups: list[list[Participant]]) -> float:
    """핸디유사: 조 내 핸디캡 편차가 작을수록 좋음."""
    spreads = []
    for g in groups:
        if len(g) > 1:
            spreads.append(stdev(p.handicap for p in g))
        else:
            spreads.append(0.0)
    if not spreads:
        return 0.0
    avg_spread = mean(spreads)
    # 핸디 범위 81~90 (stdev 최대 ~5), 10으로 정규화
    return min(avg_spread / 10.0, 1.0)


def _age_balance_cost(groups: list[list[Participant]]) -> float:
    """OB/YB 대항전: 각 조에 OB/YB가 50:50으로 배분.
    나이순 정렬 → 상위 절반 OB, 하위 절반 YB (OB가 항상 고연령 보장).
    """
    all_p = sorted(
        [p for g in groups for p in g if p.birth_year > 0],
        key=lambda p: p.birth_year,  # 오름차순 = 고연령(작은 년도) 먼저
    )
    if not all_p:
        return 0.0
    ob_ids = {p.member_id for p in all_p[: len(all_p) // 2]}

    total_deviation = 0.0
    for g in groups:
        if not g:
            continue
        ob_count = sum(1 for p in g if p.member_id in ob_ids)
        yb_count = len(g) - ob_count
        group_size = len(g)
        ideal = group_size / 2.0
        total_deviation += (ob_count - ideal) ** 2 + (yb_count - ideal) ** 2

    n_groups = sum(1 for g in groups if g)
    if n_groups == 0:
        return 0.0
    max_possible = sum(len(g) ** 2 for g in groups if g)
    return min(total_deviation / max(max_possible, 1.0), 1.0)


def _age_similarity_cost(groups: list[list[Participant]]) -> float:
    """년령대별: 조 내 나이가 비슷할수록 좋음."""
    spreads = []
    for g in groups:
        years = [p.birth_year for p in g if p.birth_year > 0]
        if len(years) > 1:
            spreads.append(stdev(years))
        else:
            spreads.append(0.0)
    if not spreads:
        return 0.0
    avg_spread = mean(spreads)
    # 출생년도 범위 1961~1979 (stdev 최대 ~6), 8로 정규화
    return min(avg_spread / 8.0, 1.0)


def _handicap_spread_max_cost(groups: list[list[Participant]]) -> float:
    """신페리오: 조 내 핸디캡 편차가 클수록 좋음 (유사의 반대)."""
    spreads = []
    for g in groups:
        if len(g) > 1:
            spreads.append(stdev(p.handicap for p in g))
        else:
            spreads.append(0.0)
    if not spreads:
        return 0.0
    avg_spread = mean(spreads)
    # 편차가 클수록 좋음 → 반전: 낮은 편차 = 높은 비용
    return max(0.0, 1.0 - avg_spread / 10.0)


# --- 비용 계산 ---

# 비용 함수 레지스트리 (키 → 함수 매핑)
_COST_FUNCTIONS = {
    "handicap_balance": lambda g, h: _handicap_balance_cost(g),
    "pairing_diversity": lambda g, h: _pairing_diversity_cost(g, h),
    "handicap_spread": lambda g, h: _handicap_spread_cost(g),
    "new_member_dist": lambda g, h: _new_member_distribution_cost(g),
    "handicap_similarity": lambda g, h: _handicap_similarity_cost(g),
    "age_balance": lambda g, h: _age_balance_cost(g),
    "age_similarity": lambda g, h: _age_similarity_cost(g),
    "handicap_spread_max": lambda g, h: _handicap_spread_max_cost(g),
}

# 비용 함수별 한글 라벨
_COST_LABELS = {
    "handicap_balance": "핸디균형",
    "pairing_diversity": "조합다양성",
    "handicap_spread": "핸디분포",
    "new_member_dist": "신규분산",
    "handicap_similarity": "핸디유사",
    "age_balance": "OB/YB균형",
    "age_similarity": "년령유사",
    "handicap_spread_max": "핸디편차",
}


def calculate_cost(
    groups: list[list[Participant]],
    history: dict[tuple[int, int], int],
    weights: dict | None = None,
) -> float:
    """종합 비용 계산. weights의 키에 해당하는 비용만 활성화."""
    w = weights or DEFAULT_WEIGHTS
    cost = 0.0
    for key, weight in w.items():
        if weight > 0 and key in _COST_FUNCTIONS:
            cost += weight * _COST_FUNCTIONS[key](groups, history)
    return cost


def calculate_cost_breakdown(
    groups: list[list[Participant]],
    history: dict[tuple[int, int], int],
    weights: dict | None = None,
) -> dict[str, float]:
    """활성화된 비용 항목별 점수 (0~100, 높을수록 좋음)."""
    w = weights or DEFAULT_WEIGHTS
    scores = {}
    raw_costs = {}
    total_weighted = 0.0
    total_weight = 0.0

    for key, weight in w.items():
        if weight <= 0 or key not in _COST_FUNCTIONS:
            continue
        raw = _COST_FUNCTIONS[key](groups, history)
        # pairing_diversity는 절대값이므로 동적 정규화
        if key == "pairing_diversity":
            normalized = min(raw / max(raw, 1.0, 0.01), 1.0)
        else:
            normalized = min(raw, 1.0)
        label = _COST_LABELS.get(key, key)
        scores[label] = max(0, 100 - normalized * 100)
        total_weighted += weight * normalized
        total_weight += weight

    if total_weight > 0:
        scores["종합"] = max(0, 100 - total_weighted / total_weight * 100)

    return scores


# --- 조 편성 ---

def _compute_group_sizes(n_participants: int, n_groups: int) -> list[int]:
    """참가자 수를 조 수로 나눠 각 조 인원 결정. 앞쪽 조가 1명 더 받음."""
    base = n_participants // n_groups
    remainder = n_participants % n_groups
    return [base + (1 if i < remainder else 0) for i in range(n_groups)]


def _split_into_groups(
    participants: list[Participant], group_sizes: list[int]
) -> list[list[Participant]]:
    """참가자 리스트를 group_sizes에 맞춰 분할."""
    groups = []
    idx = 0
    for size in group_sizes:
        groups.append(participants[idx : idx + size])
        idx += size
    return groups


def assign_groups(
    participants: list[Participant],
    slots: list[GroupSlot],
    pairing_history: dict[tuple[int, int], int],
    iterations: int = 5000,
    swap_attempts: int = 50,
    seed: int | None = None,
    weights: dict | None = None,
) -> tuple[list[list[Participant]], float]:
    """
    자동 조편성 실행.
    Random Restart Hill Climbing으로 최적 조편성 탐색.

    Returns:
        (groups, best_cost) - 각 그룹별 참가자 리스트와 최적 비용
    """
    if seed is not None:
        random.seed(seed)

    n_groups = len(slots)
    group_sizes = _compute_group_sizes(len(participants), n_groups)

    best_assignment: list[list[Participant]] | None = None
    best_cost = float("inf")

    for _ in range(iterations):
        # 무작위 초기 배정
        shuffled = random.sample(participants, len(participants))
        groups = _split_into_groups(shuffled, group_sizes)

        # 현재 비용 계산
        current_cost = calculate_cost(groups, pairing_history, weights)

        # 로컬 검색: 두 조 간 멤버 스왑
        for _ in range(swap_attempts):
            g1, g2 = random.sample(range(n_groups), 2)
            if not groups[g1] or not groups[g2]:
                continue
            i1 = random.randrange(len(groups[g1]))
            i2 = random.randrange(len(groups[g2]))

            # 스왑 실행
            groups[g1][i1], groups[g2][i2] = groups[g2][i2], groups[g1][i1]
            new_cost = calculate_cost(groups, pairing_history, weights)

            if new_cost < current_cost:
                current_cost = new_cost  # 개선됨, 유지
            else:
                # 복원
                groups[g1][i1], groups[g2][i2] = groups[g2][i2], groups[g1][i1]

        if current_cost < best_cost:
            best_cost = current_cost
            best_assignment = copy.deepcopy(groups)

    return best_assignment or [[] for _ in slots], best_cost


def swap_member(
    groups: list[list[Participant]],
    member_id: int,
    target_group_idx: int,
) -> list[list[Participant]]:
    """수동 조정: 특정 회원을 다른 조로 이동."""
    groups = copy.deepcopy(groups)
    # 회원 찾기
    source_group_idx = None
    member = None
    for gi, group in enumerate(groups):
        for pi, p in enumerate(group):
            if p.member_id == member_id:
                source_group_idx = gi
                member = p
                groups[gi].pop(pi)
                break
        if member:
            break

    if member and source_group_idx is not None:
        groups[target_group_idx].append(member)

    return groups


def remove_member(
    groups: list[list[Participant]],
    member_id: int,
) -> tuple[list[list[Participant]], Participant | None]:
    """수동 조정: 특정 회원을 조에서 제외. (수정된 groups, 제외된 Participant) 반환."""
    groups = copy.deepcopy(groups)
    for gi, group in enumerate(groups):
        for pi, p in enumerate(group):
            if p.member_id == member_id:
                groups[gi].pop(pi)
                return groups, p
    return groups, None
