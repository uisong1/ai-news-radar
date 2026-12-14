from radar import cluster
from radar.score import score_items
from tests.radar.helpers import NOW, make

TODAY = [  # 2026-12-14 실제 상위 10 제목 일부
    ("HN", "GPT-6.3 Astra"),
    ("YouTube", "Introducing GPT-6.3 Astra"),
    ("YouTube", "GPT-6.3 Astra made this entire video"),
    ("HN", "GPT-6.3 Astra is 1 point behind Claude Fable 5.2 at ~4x lower cost per task"),
    ("YouTube", "GPT-6.3 Astra at work"),
    ("HN", "OpenFace – A permanent archive for open-source AI models"),
    ("YouTube", "Latest Insane Updates That Changed How I Use Claude"),
]


def test_distinctive_tokens_keep_versions_drop_generic_and_plain_numbers():
    toks = cluster.distinctive_tokens("Introducing GPT-6.3 Astra: 10 new AI tools")
    assert toks == frozenset({"6.3", "astra"})


def test_same_story_clusters_and_others_stay_apart():
    ids = cluster.cluster_ids([t for _, t in TODAY], 2)
    assert len({ids[i] for i in range(5)}) == 1
    assert ids[5] != ids[0] and ids[6] != ids[0] and ids[5] != ids[6]


def test_one_shared_word_is_not_enough():
    ids = cluster.cluster_ids(["Astra launch party", "Astra photos"], 2)
    assert ids[0] != ids[1]


def _scored():
    items = []
    for n, (platform, title) in enumerate(TODAY):
        common = dict(raw_id=str(n), title=title, hours=24)
        if platform == "HN":
            items.append(make("HN", views=None, likes=1000 - n * 10, median=None, **common))
        else:
            items.append(make(views=200_000 - n * 1000, median=10_000.0, **common))
    return score_items(items, NOW)


def test_diversify_caps_topic_prefers_other_platform_and_notes_extra():
    scored = _scored()
    out = cluster.diversify(scored, 2, 2)
    astra = [s for s in out if "astra" in s.item.title.lower()]
    assert len(astra) == 2
    assert {s.item.platform for s in astra} == {"HN", "YouTube"}
    assert "같은 화제 3개 더" in astra[0].reason
    assert len(out) == len(scored) - 3
    # 점수 순서는 그대로
    order = [s.item.item_id for s in scored]
    assert [s.item.item_id for s in out] == [i for i in order if i in {s.item.item_id for s in out}]


def test_diversify_leaves_unique_topics_alone():
    scored = score_items([make(raw_id="a", title="Cursor agents"), make(raw_id="b", title="Sora app")], NOW)
    assert cluster.diversify(scored, 2, 2) == scored
