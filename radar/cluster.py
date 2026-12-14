"""같은 화제 묶기·자르기 (docs/plans/topic-diversity.plan.md). 순수 함수."""
import re
from dataclasses import replace

from radar import settings
from radar.score import Scored

_TOKEN_RE = re.compile(r"[a-z]+|\d+(?:\.\d+)+|\d+")
_GENERIC = frozenset(settings.CLUSTER_STOPWORDS) | frozenset(
    w for k in settings.TOPIC_KEYWORDS + settings.AI_KEYWORDS for w in k.split()
)


def distinctive_tokens(title: str) -> frozenset[str]:
    """흔한 말·큰 이름을 뺀 구별 단어. 버전 표기(6.3)는 남기고 그냥 숫자(10)는 뺀다."""
    out = set()
    for tok in _TOKEN_RE.findall((title or "").lower()):
        if tok[0].isdigit():
            if "." in tok:
                out.add(tok)
        elif len(tok) >= 3 and tok not in _GENERIC:
            out.add(tok)
    return frozenset(out)


def cluster_ids(titles: list[str], min_shared: int) -> list[int]:
    """구별 단어를 min_shared개 이상 같이 쓰는 글끼리 한 묶음 (이어지면 같은 묶음)."""
    parent = list(range(len(titles)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    tokens = [distinctive_tokens(t) for t in titles]
    for i in range(len(titles)):
        for j in range(i + 1, len(titles)):
            if len(tokens[i] & tokens[j]) >= min_shared:
                parent[root(j)] = root(i)
    return [root(i) for i in range(len(titles))]


def _choose(members: list[int], scored: list[Scored], limit: int) -> list[int]:
    """점수 1위 + (가능하면) 다른 플랫폼의 최고점, 그다음 점수순으로 limit개."""
    first = members[0]
    rest = members[1:]
    other = [i for i in rest if scored[i].item.platform != scored[first].item.platform]
    ordered = [first] + other[:1] + [i for i in rest if i not in other[:1]]
    return sorted(ordered[:limit])


def diversify(scored: list[Scored], max_per_topic: int, min_shared: int) -> list[Scored]:
    """점수순 목록에서 같은 화제는 max_per_topic개만. 대표 글 이유에 '같은 화제 N개 더'."""
    groups: dict[int, list[int]] = {}
    for i, c in enumerate(cluster_ids([s.item.title for s in scored], min_shared)):
        groups.setdefault(c, []).append(i)
    keep, extra = set(), {}
    for members in groups.values():
        chosen = _choose(members, scored, max_per_topic)
        keep.update(chosen)
        if len(members) > len(chosen):
            extra[chosen[0]] = len(members) - len(chosen)
    out = []
    for i, s in enumerate(scored):
        if i not in keep:
            continue
        if i in extra:
            s = replace(s, reason=f"{s.reason}, 같은 화제 {extra[i]}개 더")
        out.append(s)
    return out
