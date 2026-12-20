"""취향 사진 시험(합격 기준 5). 앞의 시험은 지어낸 표와 파일을 쓰고, 마지막 시험은 저장소의 표를 본다."""

from tastemap import pictures, vault

HEAD = "name_ko,file,shows,author,license,license_url,source\n"


def table(tmp_path, *rows):
    path = tmp_path / "taste_images.csv"
    path.write_text(HEAD + "".join(row + "\n" for row in rows), encoding="utf-8")
    return path


def test_reads_the_picture_and_its_credit(tmp_path):
    (tmp_path / "garam.jpg").write_bytes(b"x")
    rows = table(tmp_path, "가람,garam.jpg,가람의 사진,Kim,CC BY 4.0,https://example.org/by,https://example.org/garam")
    (picture,) = pictures.read_pictures(rows, tmp_path)["가람"]
    assert picture.path == tmp_path / "garam.jpg"
    # 무엇의 사진인지, 사진이나 그림을 만든 사람, 라이선스, 자료가 있는 곳, 바꾼 것을 함께 적는다
    assert picture.credit == "가람의 사진 · 사진·그림: Kim · [CC BY 4.0](https://example.org/by) · [출처](https://example.org/garam) · 크기를 줄임"


def test_public_domain_credit_has_no_license_link(tmp_path):
    (tmp_path / "garam.jpg").write_bytes(b"x")
    rows = table(tmp_path, "가람,garam.jpg,가람의 사진,Kim,Public domain,,https://example.org/garam")
    assert "· Public domain ·" in pictures.read_pictures(rows, tmp_path)["가람"][0].credit


def test_a_taste_can_have_several_pictures_in_the_order_of_the_table(tmp_path):
    for name in ("garam.jpg", "garam-2.jpg", "narae.jpg"):
        (tmp_path / name).write_bytes(b"x")
    rows = table(
        tmp_path,
        "가람,garam.jpg,가람의 사진,Kim,CC0,,https://example.org/garam",  # 첫 줄이 대표 사진이다
        "나래,narae.jpg,나래의 사진,Kim,CC0,,https://example.org/narae",
        "가람,garam-2.jpg,가람의 대표 예,Lee,CC BY 4.0,,https://example.org/garam-2",
        "가람,none.jpg,파일이 없는 사진,Lee,CC0,,https://example.org/none",
    )
    shown = pictures.read_pictures(rows, tmp_path)
    assert [picture.shows for picture in shown["가람"]] == ["가람의 사진", "가람의 대표 예"]
    assert len(shown["나래"]) == 1


def test_skips_pictures_that_are_not_free_or_have_no_file(tmp_path):
    (tmp_path / "garam.jpg").write_bytes(b"x")
    rows = table(
        tmp_path,
        "가람,garam.jpg,가람의 사진,Kim,CC BY-NC 4.0,,https://example.org/garam",  # 비영리 전용
        "나래,garam.jpg,나래의 사진,Kim,CC BY-ND 2.0,,https://example.org/narae",  # 변경 금지
        "다솜,garam.jpg,다솜의 사진,Kim,All rights reserved,,https://example.org/dasom",
        "라온,none.jpg,라온의 사진,Kim,CC0,,https://example.org/raon",  # 파일이 없다
    )
    assert pictures.read_pictures(rows, tmp_path) == {}
    assert pictures.read_pictures(tmp_path / "없는-표.csv", tmp_path) == {}


def test_free_licenses():
    assert all(pictures.is_free(name) for name in ("Public domain", "CC0", "CC BY 2.0", "CC BY 4.0", "CC BY-SA 3.0"))
    assert not any(pictures.is_free(name) for name in ("CC BY-NC 4.0", "CC BY-NC-SA 4.0", "CC BY-ND 2.0", "", "GFDL"))


def test_repository_pictures_are_free_and_credited():
    """저장소의 표: 지도에 있는 이름만, 자유 라이선스만, 파일과 출처 표기가 모두 있다."""
    with open(pictures.TABLE, encoding="utf-8-sig") as file:
        listed = len(file.read().strip().splitlines()) - 1
    shown = pictures.read_pictures()
    assert sum(len(found) for found in shown.values()) == listed  # 빠진 줄이 없다
    names = {row["name_ko"] for row in vault.map_rows()}
    assert set(shown) == names  # 15개 모두에 대표 사진이 있다
    for name, found in shown.items():
        assert len({picture.path for picture in found}) == len(found) <= 3  # 대표 사진 한 장에 두 장까지 더한다
        for picture in found:
            assert picture.shows and picture.author
            assert picture.source.startswith("https://commons.wikimedia.org/wiki/File:")
            assert picture.path.stat().st_size < 150_000  # 크기를 줄인 파일만 둔다
