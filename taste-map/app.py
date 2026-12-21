"""What's My Taste: 취향지도 프로젝트의 웹 앱. 좋아하는 것을 적으면 에이전트가 질문을 골라 취향의 이름을 찾아준다.

taste-map 폴더에서 실행한다.

    streamlit run app.py

화면은 세 단계다: 탐색 → 좁히기 → 내 취향 페이지.
탐색과 좁히기에서는 에이전트의 질문과 사용자의 답이 대화처럼 쌓이고, 끝나면 내 취향 페이지가 나온다.
사용자가 적은 글과 결정 기록은 이 화면에만 보여주고 파일로 남기지 않는다.
답의 길이와 Jev를 부르는 횟수에는 상한이 있다(tastemap/guard.py).
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

import streamlit as st

from tastemap import agent, config, guard, jev, mapview, page, pictures, questions, trace, vault

APP_NAME = "What's My Taste"  # 화면에 보이는 앱 이름. 프로젝트와 지도의 이름은 취향지도다
STAGES = [agent.EXPLORE, agent.NARROW, agent.PAGE]
WHY = "고른 이유"  # 에이전트가 본 것과 고른 이유를 펼쳐 보는 칸의 이름
STYLE = Path(__file__).resolve().parent / "assets" / "terminal.css"  # 맥의 터미널 창 느낌을 내는 스타일
# 신호등 단추 세 개는 누를 수 없는 꾸밈이라, 화면 읽기 기능이 읽지 않게 한 묶음으로 숨긴다
TITLE_BAR = (
    '<div class="tm-titlebar"><span class="tm-dots" aria-hidden="true"><span class="tm-dot tm-red"></span>'
    '<span class="tm-dot tm-yellow"></span><span class="tm-dot tm-green"></span></span>'
    '<span class="tm-title">whats-my-taste — 취향의 이름 찾기</span></div>'
)
NOTICE = "적은 글은 취향을 가늠하려고 Jev(OpenRouter 경유)로 보내며, 이 앱은 저장하지 않습니다. 이름이나 연락처 같은 개인정보는 적지 마세요."

# 결과 지도의 색. 바탕과 글자색은 화면 테마(.streamlit/config.toml, assets/terminal.css)와 같은 값이다.
# 점의 세 색은 어두운 바탕에서 색각이 달라도 서로 구별되는지 검사한 값이고, 그 밖의 취향은 회색으로 둔다.
MAP_SURFACE, MAP_INK, MAP_INK_SOFT, MAP_LINE = "#1b1b1e", "#e4e4e7", "#9c9c9c", "#4a4a52"
MAP_COLORS = {mapview.MINE: "#e76624", mapview.NEAR: "#00a888", mapview.ASKED: "#338ced", mapview.REST: "#6f6f78"}
MAP_SIZES = {mapview.MINE: 420, mapview.NEAR: 260, mapview.ASKED: 180, mapview.REST: 110}  # 점의 넓이
MAP_FONT = "SF Mono, Menlo, Consolas, Apple SD Gothic Neo, Malgun Gothic, monospace"
PICTURE_WIDTH = 360  # 취향 사진의 폭(픽셀)
MAP_TAB = "취향지도"  # 내 취향 페이지의 마지막 탭
MAP_PICK = "pick"  # 결과 지도에서 누른 점을 가리키는 선택의 이름
MAP_TEXT = "글로 보기"  # 지도의 취향을 글로 적어 둔 접힌 줄의 이름. 지도 안내에서도 이 이름으로 가리킨다


def show_frame() -> None:
    """창 머리와 스타일을 넣는다. 정해 둔 글자만 넣고 사용자가 적은 글은 넣지 않는다."""
    st.html(f"<style>{STYLE.read_text(encoding='utf-8')}</style>{TITLE_BAR}")


def reset() -> None:
    for key in ("bot", "session", "action", "chat", "seen", "shift"):
        st.session_state.pop(key, None)


def key_ready() -> bool:
    """Jev를 부를 키가 있는지 본다. 키의 값은 화면에 내보내지 않는다."""
    try:
        jev.read_key()
    except jev.JevError:
        return False
    return True


def say(role: str, text: str, **more) -> None:
    """대화에 말 하나를 더한다. 대화는 이 화면이 열려 있는 동안만 기억한다."""
    st.session_state.chat.append({"role": role, "text": text, **more})


def message(bot: agent.Agent, action: agent.Action) -> str:
    """에이전트가 고른 행동을 대화에 적을 글로 바꾼다."""
    if action.kind == agent.ASK:
        text = action.question.text.replace("\n", "  \n")
        if action.follows:  # 맞다고 한 이름의 이웃을 확인하는 질문
            return f"**{action.follows}**의 이웃 취향도 끌리는지 확인해 볼게요. 그만 보려면 아래의 '지금 결과 보기'를 누르세요.\n\n{text}"
        return text
    taste = bot.tastes[action.name]
    lead = "더 물어볼 것이 남지 않았습니다. 확신은 낮지만, 혹시 이 취향인가요?" if action.weak else "혹시 이 취향인가요?"
    return f"{lead}\n\n**{taste.name} ({taste.name_en})**\n\n{taste.summary}"


def setup() -> None:
    if "bot" not in st.session_state:
        bot = agent.Agent(vault.read_tastes(), jev.Jev())  # LIVE: 답을 파일에 남기지 않는다
        st.session_state.bot = bot
        st.session_state.session = bot.start()
        st.session_state.action = None
        st.session_state.chat = []
        st.session_state.seen = 0  # 대화에 이미 붙인 결정 기록의 수
        st.session_state.shift = random.randrange(100)  # 답을 적는 칸의 안내를 대화마다 다른 글부터 돌려 쓴다
    if st.session_state.action is None:
        bot, session = st.session_state.bot, st.session_state.session
        action = bot.next(session)  # 에이전트가 다음 행동을 고른다
        st.session_state.action = action
        if action.kind != agent.FINISH:
            # 지난 행동 뒤에 본 것(답 반영)부터 이번 결정까지의 기록을 이 말에 붙인다
            records = (st.session_state.seen, len(session.records))
            st.session_state.seen = len(session.records)
            # 이름을 말할 때는 그 취향의 사진(자유 라이선스, 있을 때만)을 함께 보여준다
            picture = page.picture_of(bot.tastes[action.name], pictures.read_pictures()) if action.kind == agent.NAME else None
            say("assistant", message(bot, action), kind=action.kind, records=records, picture=picture)


def show_stage(bot: agent.Agent, session: agent.Session) -> None:
    now = bot.stage(session)
    st.caption(" → ".join(f"**{name}**" if name == now else name for name in STAGES))
    if not session.done:
        st.caption(f"질문 {len(session.turns)}/{config.MAX_QUESTIONS} · 이름 {len(session.named)}/{config.MAX_NAMES}")


def show_chat(bot: agent.Agent, session: agent.Session, action: agent.Action, live: bool) -> None:
    """지금까지의 대화. live이면 말마다 에이전트가 본 것과 고른 이유를 펼쳐 볼 수 있다.

    아직 말하지 않은 취향의 이름은 이유에서 가린다.
    """
    shown = [*session.named, *([action.name] if action.kind == agent.NAME else [])]
    chat = st.session_state.chat
    for index, entry in enumerate(chat):
        with st.chat_message(entry["role"]):
            if entry["role"] == "user":
                st.text(entry["text"])  # 사용자가 적은 글은 꾸밈 문법으로 읽지 않고 글자 그대로 보여준다
                continue
            st.markdown(entry["text"])
            if not live:
                continue
            show_picture(entry.get("picture"))  # 끝난 뒤 접어 둔 대화에서는 다시 보여주지 않는다(이름 카드에 있다)
            start, end = entry["records"]
            if index:  # 첫 질문은 받은 답이 없으므로 고른 이유를 붙이지 않는다
                with st.expander(WHY):
                    for record in session.records[start:end]:
                        st.markdown(f"- {record.action}: {trace.masked(record, bot.names, shown)}")
            if index == len(chat) - 1 and action.kind == agent.NAME:
                judge_name(bot, session, action)


def judge_name(bot: agent.Agent, session: agent.Session, action: agent.Action) -> None:
    yes, no, _ = st.columns([1, 1, 2])  # 두 단추를 붙여 둔다. 좁은 화면에서는 한 줄씩 꽉 찬다
    picked = None
    if yes.button("맞다", key="yes", width="stretch"):
        picked = True
    if no.button("아니다", key="no", width="stretch"):
        picked = False
    if picked is not None:
        bot.judge(session, action.name, picked)
        say("user", "맞다" if picked else "아니다")
        st.session_state.action = None
        st.rerun()


def offer_stop(bot: agent.Agent, session: agent.Session) -> None:
    """맞다고 한 이름이 있으면, 더 묻지 않고 바로 결과를 볼 수 있게 한다."""
    if session.confirmed and st.button("지금 결과 보기", key="finish"):
        say("user", "지금 결과 보기")
        st.session_state.action = bot.stop(session)
        st.rerun()


def take_answer(bot: agent.Agent, session: agent.Session, action: agent.Action) -> None:
    st.caption(NOTICE)
    hint = questions.answer_hint(action.question, st.session_state.shift + len(session.turns))
    text = st.chat_input(hint, key="answer_text", max_chars=config.MAX_ANSWER_CHARS)
    if text is None:
        return
    text = guard.clean_answer(text)  # 화면의 글자 수 제한을 건너뛴 글도 여기서 잘린다
    if not text:
        st.warning("답을 적어 주세요.")
        return
    if not guard.SHARED.allow():
        st.warning("지금은 요청이 많아 잠시 쉬고 있습니다. 조금 뒤에 다시 답해 주세요.")
        return
    with st.chat_message("user"):
        st.text(text)
    try:
        with st.spinner("Jev에게 묻는 중"):
            bot.observe(session, action.question, text)
    except jev.JevError as error:
        # 자세한 원인은 화면에 내보내지 않는다. 터미널에는 짧은 원인만 적는다.
        print(f"Jev 오류: {guard.brief(error)}", file=sys.stderr)
        st.error("Jev에게 묻지 못했습니다. 잠시 뒤에 다시 답해 주세요.")
        return
    say("user", text)
    st.session_state.action = None
    st.rerun()


def link_line(found: list[dict]) -> str:
    """검색 링크 한 줄. 링크마다 단추 모양으로 보이므로(assets/terminal.css) 사이에는 빈칸만 둔다."""
    return " ".join(f"[{link['label']}]({link['url']})" for link in found)


def plain(text: str) -> str:
    """노트의 글을 글자 그대로 보이게 한다. 물결표 둘 사이의 글은 취소선으로 읽히기 때문이다(1958~1965 … 1959~1960)."""
    return text.replace("~", "\\~")


def guide(card: dict) -> str:
    """더 알아가기: 영상, 대표 예, 찾아볼 말, 요즘 소식을 한 묶음으로 적는다. 링크는 모두 검색 결과로 간다."""
    lines = ["- 영상으로 보기", f"  - {link_line(card['videos'])}"]
    if card["examples"]:
        lines.append("- 대표적인 것")
        lines += [f"  - {plain(item['text'])} · {link_line(item['links'])}" for item in card["examples"]]
    lines.append("- 이런 말로 찾아보세요")
    lines += [f"  - {plain(item['text'])} · {link_line(item['links'])}" for item in card["more"]]
    lines.append(f"  - {card['name']} · {link_line(card['links'])}")
    lines.append("- 요즘 소식 (최근 한 달의 검색 결과)")
    lines.append(f"  - {link_line(card['recent'])}")
    return "\n".join(lines)


def map_spec(data: dict) -> dict:
    """결과 지도를 그리는 Vega-Lite 정의. 아래에서부터 연결, 살핀 길, 점, 순서, 이름, 누른 점의 표시, 누르고 마우스를 올리는 자리를 겹친다.

    이름과 순서는 바탕색 테두리와 글자, 두 겹으로 그린다.
    점을 누르면 그 순간(pointerdown) 테두리가 생기고, 이름이 적혀 있지 않던 취향이면 이름이 나온다. 서버를 거치지 않는다.
    """
    kinds = list(MAP_COLORS)
    scale = {"domain": [-0.14, 1.14]}  # 가장자리의 점과 이름이 잘리지 않게 둘레를 비운다
    at = {
        "x": {"field": "x", "type": "quantitative", "axis": None, "scale": scale},
        "y": {"field": "y", "type": "quantitative", "axis": None, "scale": scale},
    }
    nodes = data["nodes"]
    named = [node for node in nodes if node["label"]]
    asked = [node for node in nodes if node["order"]]
    unnamed = [node for node in nodes if not node["label"]]  # 이름을 적지 않은 취향. 누르면 이름을 적는다
    # 이름이 그림 밖으로 나갈 때만 안쪽으로 붙인다(좁은 화면의 양쪽 끝 점). 글자 하나의 폭을 13픽셀로 어림한다
    half = "6.5 * length(datum.label)"
    edge = f"scale('x', datum.x) + {half} > width ? 'right' : scale('x', datum.x) - {half} < 0 ? 'left' : 'center'"
    name_mark = {"type": "text", "dy": -20, "fontSize": 13, "fontWeight": "bold", "align": {"expr": edge}}
    order_mark = {"type": "text", "dx": 15, "dy": 13, "align": "left", "fontSize": 11}
    halo = {"color": MAP_SURFACE, "stroke": MAP_SURFACE, "strokeWidth": 5}  # 글자 뒤에 까는 바탕색 테두리. 선이나 점과 겹쳐도 읽힌다
    picked = {"condition": {"param": MAP_PICK, "empty": False, "value": 1}, "value": 0}  # 누른 점에서만 보인다
    pick_mark = {**name_mark, "align": {"expr": edge.replace("datum.label", "datum.name")}}
    pick_text = {**at, "text": {"field": "name", "type": "nominal"}, "opacity": picked}
    return {
        "height": 440,
        "background": "transparent",
        "config": {"view": {"stroke": None}, "font": MAP_FONT},
        "layer": [
            {
                "data": {"values": data["edges"]},
                "mark": {"type": "rule", "color": MAP_LINE, "strokeWidth": 1},
                "encoding": {**at, "x2": {"field": "x2"}, "y2": {"field": "y2"}},
            },
            {
                "data": {"values": data["path"]},
                "mark": {"type": "line", "color": MAP_INK_SOFT, "strokeWidth": 2, "strokeDash": [6, 4]},
                "encoding": {**at, "order": {"field": "step", "type": "quantitative"}},
            },
            {
                "data": {"values": nodes},
                "mark": {"type": "circle", "opacity": 1, "stroke": MAP_SURFACE, "strokeWidth": 2},
                "encoding": {
                    **at,
                    "color": {
                        "field": "kind",
                        "type": "nominal",
                        "scale": {"domain": kinds, "range": [MAP_COLORS[kind] for kind in kinds]},
                        # 범례는 두 줄로 나눠, 좁은 화면에서도 잘리지 않게 한다
                        "legend": {"title": None, "orient": "bottom", "columns": 2, "labelColor": MAP_INK, "labelFontSize": 12},
                    },
                    "size": {
                        "field": "kind",
                        "type": "nominal",
                        "scale": {"domain": kinds, "range": [MAP_SIZES[kind] for kind in kinds]},
                        "legend": None,
                    },
                },
            },
            # 순서를 먼저, 이름을 나중에 그린다. 둘이 겹치면 이름이 보인다
            {"data": {"values": asked}, "mark": {**order_mark, **halo}, "encoding": {**at, "text": {"field": "order", "type": "nominal"}}},
            {"data": {"values": asked}, "mark": {**order_mark, "color": MAP_INK}, "encoding": {**at, "text": {"field": "order", "type": "nominal"}}},
            {"data": {"values": named}, "mark": {**name_mark, **halo}, "encoding": {**at, "text": {"field": "label", "type": "nominal"}}},
            {"data": {"values": named}, "mark": {**name_mark, "color": MAP_INK}, "encoding": {**at, "text": {"field": "label", "type": "nominal"}}},
            # 누른 점의 표시: 점 둘레의 테두리, 그리고 이름이 적혀 있지 않던 취향의 이름
            {
                "data": {"values": nodes},
                "mark": {"type": "point", "shape": "circle", "size": 900, "color": MAP_INK, "strokeWidth": 2},
                "encoding": {**at, "opacity": picked},
            },
            {"data": {"values": unnamed}, "mark": {**pick_mark, **halo}, "encoding": pick_text},
            {"data": {"values": unnamed}, "mark": {**pick_mark, "color": MAP_INK}, "encoding": pick_text},
            {
                # 누르고 마우스를 올리는 자리는 점보다 넓게 잡는다. 보이지 않는 원이 누름을 받고 설명을 띄운다
                "data": {"values": nodes},
                # 누르는 순간 고른다. 빈 곳을 누르면 풀린다
                "params": [{"name": MAP_PICK, "select": {"type": "point", "fields": ["name"], "on": "pointerdown", "toggle": False}}],
                "mark": {"type": "circle", "opacity": 0, "size": 1100},
                "encoding": {
                    **at,
                    "tooltip": [
                        {"field": "title", "type": "nominal", "title": "이름"},
                        {"field": "field", "type": "nominal", "title": "분야"},
                        {"field": "summary", "type": "nominal", "title": "설명"},
                        {"field": "note", "type": "nominal", "title": "이번 대화"},
                    ],
                },
            },
        ],
    }


def show_map(data: dict) -> None:
    """결과 지도. 내 취향과 이웃은 이름을 적고, 그 밖의 취향은 누르면 이름이, 마우스를 올리면 이름과 설명이 나온다.

    설명은 포인터가 움직일 때만 뜨고 점을 눌러서는 뜨지 않으므로, 손가락으로 쓰는 화면에는 글로 보는 쪽을 알려 준다.
    """
    nodes = data["nodes"]
    st.subheader("지도로 보기", anchor=False)
    st.caption(
        f"지도에 있는 취향 {len(nodes)}개와 그 연결입니다. 숫자와 점선은 에이전트가 취향을 살핀 순서입니다(전체를 묻는 첫 질문은 뺐습니다). "
        f"점을 누르면 그 취향의 이름이 표시되고, 마우스를 올리면 설명이 나옵니다. 손가락으로 쓰는 화면에서는 설명을 아래 '{MAP_TEXT}'에서 볼 수 있습니다."
    )
    mine = [node["name"] for node in nodes if node["kind"] == mapview.MINE]
    alt = f"취향지도. 내 취향: {', '.join(mine) or '없음'}. 살핀 순서: {' → '.join(point['name'] for point in data['path']) or '없음'}."
    st.vega_lite_chart(spec=map_spec(data), width="stretch", theme=None, alt=alt)
    with st.expander(MAP_TEXT):  # 마우스를 올릴 수 없는 화면에서도 같은 내용을 볼 수 있게 한다
        for kind in mapview.KINDS:
            for node in nodes:
                if node["kind"] == kind:
                    st.markdown(f"- {node['title']} · {node['field']} · {kind} · {node['note']}")


def show_picture(picture: dict | None) -> None:
    """취향의 사진, 출처 표기, 다른 사진을 찾는 링크. 사진이 없는 취향이면 아무것도 보여주지 않는다."""
    if not picture:
        return
    st.image(picture["path"], width=PICTURE_WIDTH)
    st.caption(picture["credit"])
    st.caption(f"{link_line([picture['more']])} · 이미지 검색 결과가 새 창에서 열립니다.")


def show_more_pictures(found: list[dict]) -> None:
    """설명과 대표 예에 나오는 것의 사진. 한 줄에 두 장씩 놓고 사진마다 출처 표기를 단다. 좁은 화면에서는 한 줄에 한 장이 된다."""
    for start in range(0, len(found), 2):
        for column, picture in zip(st.columns(2), found[start : start + 2]):
            with column:
                st.image(picture["path"], width="stretch")
                st.caption(picture["credit"])


def show_read(read: dict | None) -> None:
    """이 이름을 어느 답에서 읽었는지 보여준다. 답은 대화의 사용자 줄과 같은 모양으로, 글자 그대로 보여준다."""
    if not read:
        return
    st.markdown("**이 답에서 읽었습니다**")
    with st.chat_message("user"):
        st.text(read["answer"])
    if read["features"]:
        st.caption("이 답이 닿은 특징")
        for line in read["features"]:
            st.markdown(f"- {plain(line)}")
    elif read["asked"] is None:
        st.caption("처음 적어 주신 글에서 읽었습니다.")
    else:
        st.caption(f"이웃 취향({read['asked']})을 묻는 질문에 하신 답입니다.")
    if read["less"]:
        st.caption("덜 끌린 쪽")
        for line in read["less"]:
            st.markdown(f"- {plain(line)}")


def show_card(card: dict) -> None:
    """이름 카드 하나. 제목은 이름(h3) 아래에 특징·뿌리·이웃 취향·더 알아가기(h4)가 온다.

    대표 사진은 설명 위에, 설명과 대표 예에 나오는 것의 사진은 설명 바로 아래에 둔다.
    """
    st.subheader(f"{card['name']} ({card['name_en']})", anchor=False)
    st.caption(card["field"])
    show_picture(card["picture"])
    st.markdown(plain(card["summary"]))
    show_more_pictures(card["pictures"])
    show_read(card["read"])
    st.markdown("#### 특징")
    for line in card["features"]:
        st.markdown(f"- {plain(line)}")
    st.markdown("#### 뿌리")
    for line in card["roots"]:
        st.markdown(f"- {plain(line)}")
    st.markdown("#### 이웃 취향")
    if not card["neighbors"]:
        st.markdown("- 기준을 넘는 이웃이 없습니다.")
    for near in card["neighbors"]:
        mark = " · 다른 분야" if near["other_field"] else ""
        st.markdown(f"- {near['name']} ({near['field']}{mark})")
    st.markdown("#### 더 알아가기")
    st.markdown(guide(card))
    st.caption("링크를 누르면 그 서비스의 검색 결과가 새 창에서 열립니다. 검색 결과는 이 앱이 확인한 내용이 아닙니다.")
    with st.expander("참고한 자료"):  # 근거는 글 사이에 넣지 않고, 눌러야 보이게 접어 둔다
        for source in card["sources"]:
            link = f" [{source['url']}]({source['url']})" if source["url"] else ""
            st.markdown(f"- {source['text']}{link}")
            used = card["places"].get(source["name"])
            if used:
                st.caption("참고한 곳: " + plain(" · ".join(used)))


def show_page(bot: agent.Agent, session: agent.Session) -> None:
    """내 취향 페이지. 이름마다 탭 하나, 결과 지도는 마지막 탭에 둔다. 이름을 찾지 못했으면 탭 없이 지도만 보여준다."""
    data = page.build(bot, session)
    st.header("내 취향", anchor=False)
    if data["unknown"]:
        st.info(f"아직 모르겠습니다. 질문 {data['questions']}개로는 기준을 넘는 취향을 찾지 못했습니다. 지도에 없는 취향일 수도 있습니다.")
    cards = data["cards"]
    if not cards:
        show_map(data["map"])
        return
    tabs = st.tabs([card["name"] for card in cards] + [MAP_TAB])
    for card, tab in zip(cards, tabs):
        with tab:
            show_card(card)
    with tabs[-1]:
        show_map(data["map"])


def show_ending(bot: agent.Agent, session: agent.Session, action: agent.Action) -> None:
    """내 취향 페이지 아래에 나눈 대화와 결정 기록 전체를 접어 둔다. 끝난 뒤에는 이름을 가리지 않는다."""
    with st.expander("나눈 대화"):
        show_chat(bot, session, action, live=False)
    with st.expander("에이전트의 결정 기록"):
        for record in session.records:
            st.markdown(f"- {record.step}번째 질문 뒤 · {record.stage} · {record.action}: {record.reason}")
    if st.button("처음부터 다시", key="again"):
        reset()
        st.rerun()


def main() -> None:
    st.set_page_config(page_title=APP_NAME)
    show_frame()
    st.title(APP_NAME)
    st.caption("모르는 취향을 찾아줍니다.")
    if not key_ready():
        st.error("OpenRouter 키가 없어 질문을 시작할 수 없습니다. 저장소 루트의 .env에 키를 적은 뒤 다시 실행해 주세요.")
        st.stop()
    setup()
    bot, session, action = st.session_state.bot, st.session_state.session, st.session_state.action
    show_stage(bot, session)
    if action.kind == agent.FINISH:
        show_page(bot, session)
        show_ending(bot, session, action)
        return
    show_chat(bot, session, action, live=True)
    if action.kind == agent.ASK:
        offer_stop(bot, session)
        take_answer(bot, session, action)


main()
