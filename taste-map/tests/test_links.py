"""검색 링크 시험. 네트워크를 쓰지 않는다. 취향은 시험용으로 지어낸 것이다."""

from urllib.parse import parse_qs, urlparse

from tastemap import links
from tastemap.vault import Taste

SOUND = Taste("가람", name_en="Garam Pop", field="음악")
LOOK = Taste("나래", name_en="Na-rae Style", field="사진")
IDEA = Taste("다솜", name_en="dasom", field="미학 개념")


def query(url):
    values = parse_qs(urlparse(url).query)
    return (values.get("q") or values.get("search_query"))[0]


def test_head_drops_the_explanation_but_keeps_colons_inside_quotes_and_brackets():
    assert links.head("바우하우스(Bauhaus): 이 양식과 함께 이름이 오르는 학교") == "바우하우스(Bauhaus)"
    assert links.head('미술관 전시 "Punk: Chaos to Couture"(2013)') == '미술관 전시 "Punk: Chaos to Couture"(2013)'
    assert links.head("『어떤 책: 부제』(2011): 이 전시를 다시 읽은 글 모음") == "『어떤 책: 부제』(2011)"
    assert links.head("  일본 AOR ") == "일본 AOR"


def test_item_links_search_for_the_item_and_the_taste_name():
    found = links.for_item(SOUND, "뮤작(Muzak): 상업용 배경음악")
    assert [link["label"] for link in found] == ["구글", "유튜브"]
    assert found[0]["url"].startswith("https://www.google.com/search?q=")
    assert found[1]["url"].startswith("https://www.youtube.com/results?search_query=")
    assert query(found[0]["url"]) == query(found[1]["url"]) == "뮤작(Muzak) 가람"
    assert "(" not in found[0]["url"] and " " not in found[0]["url"]  # 주소에 그대로 넣으면 안 되는 글자는 바꿔 적는다


def test_link_kinds_follow_the_field():
    assert [link["label"] for link in links.for_item(LOOK, "어떤 사진가")] == ["구글", "이미지", "유튜브"]
    assert "tbm=isch" in links.for_item(LOOK, "어떤 사진가")[1]["url"]
    assert [link["label"] for link in links.for_item(IDEA, "어떤 개념")] == ["구글", "유튜브"]  # 유튜브는 모든 분야에 붙는다

    assert [link["label"] for link in links.for_taste(SOUND)] == ["유튜브", "구글", "인스타그램 #garampop"]
    look = links.for_taste(LOOK)
    assert [link["label"] for link in look] == ["이미지", "구글", "인스타그램 #naraestyle"]
    assert query(look[0]["url"]) == query(look[1]["url"]) == "나래"
    assert look[2]["url"] == "https://www.instagram.com/explore/tags/naraestyle/"
    assert [link["label"] for link in links.for_taste(IDEA)] == ["구글"]


def test_example_links_search_for_the_example_itself():
    found = links.for_example(SOUND, "어떤 가수(某歌手), 『어떤 음반』(1981)")
    assert [link["label"] for link in found] == ["구글", "유튜브"]
    assert query(found[0]["url"]) == query(found[1]["url"]) == "어떤 가수(某歌手), 『어떤 음반』(1981)"  # 취향 이름을 덧붙이지 않는다
    assert [link["label"] for link in links.for_example(LOOK, "어떤 사진가")] == ["구글", "이미지", "유튜브"]
    assert [link["label"] for link in links.for_example(IDEA, "어떤 책")] == ["구글", "유튜브"]


def test_recent_links_search_the_last_month_with_words_that_fit_the_field():
    sound, look, idea = links.recent(SOUND), links.recent(LOOK), links.recent(IDEA)
    assert [link["label"] for link in sound] == ["공연", "전시", "새 소식"]
    assert [link["label"] for link in links.recent(Taste("마루", field="영화"))] == ["상영", "영화제", "새 소식"]
    assert [link["label"] for link in look] == [link["label"] for link in idea] == ["전시", "행사", "새 소식"]
    assert [query(link["url"]) for link in sound] == ["가람 공연", "가람 전시", "가람"]
    for link in [*sound, *look, *idea]:
        assert link["url"].startswith("https://www.google.com/search?") and "tbs=qdr:m" in link["url"]  # 최근 한 달
    assert "tbm=nws" in sound[2]["url"] and "tbm=nws" not in sound[0]["url"]


def test_no_instagram_link_without_an_english_name():
    assert [link["label"] for link in links.for_taste(Taste("라온", field="음악"))] == ["유튜브", "구글"]


def test_video_links_are_given_for_every_field_with_a_word_for_the_field():
    sound, idea = links.videos(SOUND), links.videos(IDEA)
    assert [link["label"] for link in sound] == [link["label"] for link in idea] == ["유튜브", "설명 영상", "영어 설명 영상"]
    assert all(link["url"].startswith("https://www.youtube.com/results?search_query=") for link in sound + idea)
    assert [query(link["url"]) for link in sound] == ["가람 음악", "가람 음악 설명", "what is Garam Pop music"]
    assert [query(link["url"]) for link in idea] == ["다솜 미학", "다솜 미학 설명", "what is dasom aesthetics"]
    # 영어 이름이 없으면 영어 설명 영상은 빼고, 분야를 모르면 이름만으로 찾는다
    plain = links.videos(Taste("마루", field="모르는 분야"))
    assert [(link["label"], query(link["url"])) for link in plain] == [("유튜브", "마루"), ("설명 영상", "마루 설명")]


def test_the_field_word_is_not_repeated_when_the_name_already_has_it():
    street = Taste("거리 사진", name_en="Street photography", field="사진")
    assert [query(link["url"]) for link in links.videos(street)] == ["거리 사진", "거리 사진 설명", "what is Street photography"]
    assert query(links.more_pictures(street)["url"]) == "거리 사진"


def test_more_pictures_link_is_an_image_search_for_the_name_and_the_field():
    more = links.more_pictures(IDEA)
    assert more["label"] == "다른 사진 보기" and "tbm=isch" in more["url"]
    assert query(more["url"]) == "다솜 미학"
