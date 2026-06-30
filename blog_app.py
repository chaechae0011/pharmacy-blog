import streamlit as st
import anthropic
import fitz
import json
import re
from datetime import datetime

# ── 모델 ──────────────────────────────────────────
MODEL_MAIN  = "claude-sonnet-4-6"
MODEL_LIGHT = "claude-haiku-4-5-20251001"

# ── 고정 문구 ──────────────────────────────────────
DISCLAIMER = "새종로약국 블로그의 모든 포스팅은 특정 제품 광고 목적이 아닌 약국에서 직접 고르고 선별하여 취급하는 의약품 및 식품류를 대상으로 합니다. 올바른 사용을 위한 정보 제공 목적으로 게시하는 점 참고해 주시기 바랍니다."

PHARMACY_FOOTER = """

상황에 따라 적합한 제품이 달라질 수 있어, 직접 방문하시면 더 세심하게 안내드릴게요 😊

━━━━━━━━━━━━━━━━━━━━━━━━━━
📍 새종로약국 안내
서울 종로구 종로 199-2 1-3층 (종로5가역 13번출구 바로 앞)
🔮 2층 프라이빗 1:1 맞춤상담 | 📡 인바디 770S 측정 가능
🕐 월-금 09:00-20:30 / 토 09:00-19:00 / 일 10:00-19:00
💊 365일 연중무휴 | 💳 온누리상품권·서울페이·임신출산바우처 사용 가능
━━━━━━━━━━━━━━━━━━━━━━━━━━"""

FORMAT_TAG_GUIDE = """[서식 지시 태그 - 네이버 에디터에서 약사가 그대로 적용합니다]

◆ 글꼴 (기본 본문은 '나눔고딕', 가운데 정렬)
- [도입부]문구[/도입부]
   → 글 맨 처음 후킹 1곳에만. '나눔명조'체 + 인용부호("") 장식 + 가운데 정렬.
   → 두 줄까지 권장. 줄바꿈은 실제 줄바꿈으로.
   → 예) [도입부]올여름,
땀과 기력 걱정 없이 보내는 법[/도입부]
- [손글씨]문구[/손글씨]
   → '다시시작해' 폰트 + 파란 글씨. 독자의 증상·상황을 감성적으로 묘사할 때만.
   → 반드시 한 줄씩 끊어서. 글 전체 1~2곳만 (남발 금지).
   → 예) [손글씨]조금만 움직여도 땀이 줄줄 흐르고,
물을 마셔도 목은 계속 마른 것 같고.[/손글씨]

◆ 강조 (각각 역할이 다름 - 한 구절에 겹쳐 쓰지 말 것)
- [노란형광펜]텍스트[/노란형광펜] : 노란 형광펜. 글의 핵심어·결론 1~2곳에만.
- [파란형광펜]텍스트[/파란형광펜] : 파란 형광펜. 보조 키워드·소주제 구분용. 노란 형광펜과 다른 줄에.
- [파랑]텍스트[/파랑] : 파란 '글씨'(형광펜 아님). 성분명·함량·수치 등 전문 정보 강조.
- [빨강]텍스트[/빨강] : 빨간 글씨. 주의·금기·부작용 전용.
- [굵게]텍스트[/굵게] : 볼드.

◆ 소제목 / 구조
- [소제목]윗줄 | 아랫줄[/소제목]
   → 모서리 접힌 '포스트잇' 박스로 섹션을 구분. 본문보다 글씨 크게 + 가운데 정렬.
   → 윗줄 = 이모지 1개 + 핵심어, 아랫줄(| 뒤) = '— 부제' 형태로 표시.
   → 아랫줄이 필요 없으면 | 없이 윗줄만.
   → 예) [소제목]💧 뽀송한 여름 | 다한증 관리[/소제목]
- [표시작] 표 내용 [표끝] : 비교표 위치.

◆ 기타
- [사진:설명] : 사진 위치 지정 (한 줄, 약국 실사 기준)."""

# 구체적 금액(직접 가격)만 차단 — 상대적 가격·가성비 비교는 허용
PRICE_RE = re.compile(r'\d[\d,]*\s*원(?![가-힣A-Za-z])|₩\s*\d|\$\s*\d')

POST_TYPES = ["신상소개", "제품비교(2~3개)", "여러제품추천(주제별)", "증상·성분정보"]
TYPE_DESC  = {
    "신상소개":          "새로 입고된 제품 1개를 소개합니다.",
    "제품비교(2~3개)":   "비슷한 제품 2~3개를 정밀 비교합니다.",
    "여러제품추천(주제별)": "하나의 주제로 여러 제품을 묶어 소개합니다. (예: 여름 관리템 총정리)",
    "증상·성분정보":     "증상이나 성분 중심의 정보성 글입니다.",
}

# ── 페이지 설정 ────────────────────────────────────
st.set_page_config(
    page_title="새종로약국 블로그 자동화",
    page_icon="🏥",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ── 커스텀 CSS ─────────────────────────────────────
st.markdown("""
<style>
/* 전체 배경 */
.stApp { background-color: #f8f9fb; }

/* 상단 스테퍼 */
.stepper-wrap { display:flex; gap:0; margin-bottom:1.5rem; }
.step-item { flex:1; text-align:center; padding:8px 4px; font-size:0.78rem;
             border-bottom:3px solid #e0e0e0; color:#999; font-weight:500; }
.step-item.done  { border-color:#4caf50; color:#4caf50; }
.step-item.active { border-color:#1565c0; color:#1565c0; font-weight:700; }

/* 카드 */
.card { background:#fff; border-radius:12px; padding:1.4rem 1.6rem;
        box-shadow:0 1px 4px rgba(0,0,0,.08); margin-bottom:1rem; }

/* 태그 칩 */
.tag-chip { display:inline-block; background:#e8f0fe; color:#1a56db;
            border-radius:20px; padding:4px 12px; margin:3px;
            font-size:0.82rem; font-weight:500; }

/* 복사 완료 토스트 */
.copy-toast { background:#323232; color:#fff; padding:8px 16px;
              border-radius:8px; font-size:0.85rem; }

/* 섹션 번호 뱃지 */
.sec-badge { background:#1565c0; color:#fff; border-radius:50%;
             width:22px; height:22px; display:inline-flex;
             align-items:center; justify-content:center; font-size:0.75rem; }
</style>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════
# 유틸: 상단 스테퍼
# ══════════════════════════════════════════════════
def render_stepper(current: int):
    steps = ["입력", "키워드", "제목→구조", "작성", "완성"]
    html = '<div class="stepper-wrap">'
    for i, s in enumerate(steps):
        cls = "done" if i < current else ("active" if i == current else "step-item")
        icon = "✓ " if i < current else ""
        html += f'<div class="step-item {cls}">{icon}{s}</div>'
    html += '</div>'
    st.markdown(html, unsafe_allow_html=True)


# ══════════════════════════════════════════════════
# 유틸: API + JSON 파싱
# ══════════════════════════════════════════════════
def get_client():
    return anthropic.Anthropic(api_key=st.session_state.get("api_key", ""))


def _parse_json(raw: str) -> dict:
    clean = re.sub(r'```json|```', '', raw).strip()
    s, e = clean.find('{'), clean.rfind('}')
    if s == -1 or e == -1: raise ValueError("JSON 없음")
    j = clean[s:e+1]
    buf, in_str, esc = [], False, False
    for ch in j:
        if esc: buf.append(ch); esc = False
        elif ch == '\\': buf.append(ch); esc = True
        elif ch == '"': buf.append(ch); in_str = not in_str
        elif in_str and ch in '\n\r\t': buf.append(' ')
        elif in_str and ord(ch) < 0x20: buf.append(' ')
        else: buf.append(ch)
    return json.loads(''.join(buf))


def call_json(prompt: str, max_tokens=2000, model=MODEL_LIGHT) -> dict:
    client = get_client()
    for attempt in range(2):
        r = client.messages.create(model=model, max_tokens=max_tokens,
                                   messages=[{"role":"user","content":prompt}])
        raw = r.content[0].text
        try: return _parse_json(raw)
        except (ValueError, json.JSONDecodeError):
            if attempt == 0:
                prompt += "\n\n반드시 완결된 JSON만 출력. 문자열 내 줄바꿈·설명·마크다운 금지."
            else:
                st.error(f"JSON 파싱 실패. 원문:\n{raw[:300]}")
                raise


def call_text(prompt: str, max_tokens=6000) -> str:
    client = get_client()
    r = client.messages.create(model=MODEL_MAIN, max_tokens=max_tokens,
                               messages=[{"role":"user","content":prompt}])
    return r.content[0].text


def stream_text(prompt: str, placeholder, max_tokens=6000) -> str:
    client = get_client()
    full = ""
    with client.messages.stream(model=MODEL_MAIN, max_tokens=max_tokens,
                                messages=[{"role":"user","content":prompt}]) as s:
        for chunk in s.text_stream:
            full += chunk
            placeholder.markdown(full + "▌")
    placeholder.markdown(full)
    return full


# ══════════════════════════════════════════════════
# PDF 처리
# ══════════════════════════════════════════════════
def parse_pdfs_with_info(files, product_list):
    """제품별 이름·종류 정보를 포함해서 PDF 파싱"""
    combined = ""
    for i, f in enumerate(files):
        doc = fitz.open(stream=f.read(), filetype="pdf")
        text = "".join(p.get_text() for p in doc)
        doc.close()
        if "전문의약품" in text:
            return None, f.name
        # 제품명·종류를 구분선에 포함 → AI가 각 제품을 정확히 구분
        info = product_list[i] if i < len(product_list) else {"name": f.name, "category": "일반의약품"}
        combined += f"\n\n===== [제품: {info['name']} | 종류: {info['category']}] =====\n{text}\n"
    return combined, None





def extract_product_names(pdf_text: str):
    """제품명 목록 추출 (새 형식: [제품: 이름 | 종류: 카테고리])"""
    # 새 형식
    names = re.findall(r'===== \[제품: (.+?) \| 종류: .+?\] =====', pdf_text)
    if names:
        return names
    # 구버전 형식 fallback
    old_names = re.findall(r'===== \[제품: (.+?)\] =====', pdf_text)
    return [re.sub(r'\.(pdf|PDF)$','',n) for n in old_names] if old_names else []


def extract_product_info(pdf_text: str):
    """제품명+종류 목록 추출 → [{name, category}]"""
    matches = re.findall(r'===== \[제품: (.+?) \| 종류: (.+?)\] =====', pdf_text)
    if matches:
        return [{"name": m[0], "category": m[1]} for m in matches]
    # 구버전 fallback
    old_names = re.findall(r'===== \[제품: (.+?)\] =====', pdf_text)
    return [{"name": re.sub(r'\.(pdf|PDF)$','',n), "category": "일반의약품"} for n in old_names]


def sample_pdf(pdf_text: str, total=1500) -> str:
    headers = re.findall(r'===== \[제품: .+?\] =====', pdf_text)
    parts   = re.split(r'===== \[제품: .+?\] =====', pdf_text)
    parts   = [p.strip() for p in parts if p.strip()]
    if not parts: return pdf_text[:total]
    per = total // len(parts)
    return "\n\n".join(f"{h}\n{p[:per]}" for h,p in zip(headers, parts))


def kw_coverage(kw: str, text: str) -> float:
    """키워드(여러 단어 조합)의 단어들이 본문에 얼마나 들어있는지 비율(0~1).
    SEO 키워드는 '다한증 약국 일반의약품'처럼 단어 조합이라 통째 매칭이 아니라
    단어 단위로 본다. 띄어쓰기 변형도 잡도록 공백 제거 버전도 함께 확인."""
    text_ns = text.replace(" ", "")
    tokens = [t for t in re.split(r'\s+', kw.strip()) if t]
    if not tokens:
        return 0.0
    hit = sum(1 for t in tokens if (t in text) or (t.replace(" ", "") in text_ns))
    return hit / len(tokens)


# ══════════════════════════════════════════════════
# 파이프라인 함수
# ══════════════════════════════════════════════════
def analyze_posts(product_name, post_type, pdf_text):
    names = extract_product_names(pdf_text)
    products_str = f"비교 제품: {', '.join(names)}" if len(names)>1 else ""
    prompt = f"""네이버 블로그 SEO 전문가입니다.
주제: {product_name} | 유형: {post_type}
{products_str}
PDF 샘플: {sample_pdf(pdf_text, 1500)}

모든 제품을 동등하게 고려해 분석하세요.

1. 네이버 상위 블로그 공통 구조 3가지
2. 키워드를 아래 3가지로 분류해서 총 14개 뽑으세요:

   [상위 키워드 6개] 검색량 많고 경쟁 높은 메인 키워드
   예: "더마그램 연질캡슐", "콜라겐 영양제 추천", "피부영양제 약국"

   [롱테일 키워드 4개] 구체적 증상·상황·고민이 담긴 키워드
   - 약국 공식 블로그 기준: 정보 탐색형만 허용
   - 허용: "피부건조증 심할때 영양제", "연질캡슐 흡수율 차이", "콜라겐 복용법 식전 식후"
   - 금지: "복용후기", "한달 변화", "먹고 나서 어떻게", "솔직후기" 등 개인 체험담 형식
     (약국 공식 블로그는 체험담·후기 형식 키워드 사용 불가 - 약사법 준수)

   [차별화 키워드 4개] 다른 블로그에서 잘 쓰지 않는 독창적 키워드
   - 약사·약국 전문성을 담은 키워드
   - 예: "약사가 추천하는 콜라겐", "약국에서 상담받고 고르는 피부영양제"
3. 차별화 포인트 3가지
4. 약국 전문성 포인트 3가지

JSON만 출력:
{{"common_structure":["구조1","구조2","구조3"],"keywords":{{"상위":["k1","k2","k3","k4","k5","k6"],"롱테일":["k1","k2","k3","k4"],"차별화":["k1","k2","k3","k4"]}},"differentiation":["d1","d2","d3"],"pharmacy_points":["p1","p2","p3"]}}"""
    return call_json(prompt, 2500)


def gen_titles(product_name, post_type, pdf_text, keywords, analysis):
    """제목 후보 3개만 생성 (구조 설계 전 단계)"""
    names = extract_product_names(pdf_text)
    names_str = ', '.join(names) if names else product_name
    products_rule = (f"\n- 제품(의약품) 이름을 제목에 나열해 넣기: {names_str}"
                     "\n  · 여러 개면 가운뎃점(·) 또는 쉼표로 나열, 중복 없이 모두 포함"
                     if names else
                     f"\n- 핵심 제품/성분명({product_name})을 제목에 넣기")
    kw_str = ', '.join(keywords) if isinstance(keywords, list) else ', '.join(
        k for g in keywords.values() for k in g)
    first_kw = kw_str.split(',')[0].strip() if kw_str else product_name

    prompt = f"""당신은 20년차 헬스케어 마케터 겸 네이버 블로그 SEO 전문가입니다.

주제: {product_name} | 유형: {post_type}
키워드: {kw_str}
제품(의약품) 이름: {names_str}
PDF 샘플: {sample_pdf(pdf_text, 1200)}

=== 제목 3개 작성 ===

[제목이 해야 하는 일]
- 독자가 0.3초 안에 "나 이야기네" 또는 "이거 궁금했는데" 느끼게 만들기
- "{first_kw}" 키워드 반드시 포함{products_rule}
- ★ 모든 제목은 끝에 약국명을 붙인다: " | 새종로약국" (지역 강조가 필요하면 " | 종로5가역 약국")
- 의약품 광고 가이드라인 준수: 효능 단정·구체 금액(직접 가격) 표기·과장 표현 금지
- 하이픈(-) 사용, 대시(—) 금지
- 길이: 후킹+핵심 키워드는 앞쪽 25~30자 안에 배치(모바일 노출), 그 뒤 제품명 나열 + 약국명은 길어져도 됨

[실제 새종로약국 제목 예시 - 이 결을 따르세요]
- "약국에서 준비하는 여름 관리템! 보생원액·노스엣액·스웨트롤패드액·드라이언액 총정리 | 새종로약국"
- "여름 약국 다이어트 보조제, 어떻게 골라야 할까? 아이미산·아시원정·알룬정·엘칸정 | 종로5가역 약국"

[3개는 반드시 서로 다른 구조 틀을 써야 합니다]
아래 6가지 중 3개를 골라 각각 다른 결로:

① 증상 먼저형 - 독자 불편함이 제목 앞에
   예시: "퇴근만 하면 다리가 돌덩이처럼 무거운 이유, 디오스민정 안내 | 새종로약국"

② 질문형 - 독자가 실제로 검색할 법한 질문
   예시: "치질약 처방전 없이 살 수 있나요? 치센·푸레파인 정리 | 새종로약국"

③ 약사 시점형 - 약사 현장 경험·전문성 앞세우기
   예시: "약사가 여름마다 가장 많이 받는 질문, 다한증 치료제 노스엣·드라이언 | 새종로약국"

④ 발견·반전형 - 독자가 몰랐던 사실, 의외의 정보
   예시: "이름은 달라도 성분은 같다, 다한증 치료제 고르는 기준 노스엣·드라이언 | 새종로약국"

⑤ 페르소나형 - 특정 독자를 직접 호명
   예시: "흰 옷 못 입는 분 주목, 다한증 치료제 사용법 스웨트롤·드라이언 | 새종로약국"

⑥ 상황·시즌형 - 지금 이 순간의 필요 자극
   예시: "여름 오기 전에 읽어두세요, 땀 관리템 보생·노스엣·드라이언 총정리 | 새종로약국"

[절대 금지]
- 3개 제목이 모두 같은 패턴 ("A·B 총정리 | 새종로약국" × 3 금지)
- 클리셰("완벽정리", "A부터 Z까지") 남용 (단, '총정리'는 묶음 추천 글 1개에는 허용)
- 약국명 누락

JSON만 출력:
{{"title_candidates":["제목1","제목2","제목3"]}}"""
    return call_json(prompt, 1200)


def design_sections(product_name, post_type, pdf_text, keywords, title):
    """확정된 제목에 맞춰 섹션 구조 + 강조 포인트 설계"""
    type_guide = {
        "신상소개": "독자 공감 → 핵심 혜택 → 성분 요점 → 복용법 → 추천대상 → 꿀팁",
        "제품비교(2~3개)": "독자 고민 공감 → 제품별 설명 → 비교표 → 상황별 선택가이드 (★구체 금액·효능 우열 단정 금지. 성분·함량 동등성, 제형·사용감·적응증 범위, 상대적 가성비는 비교 가능)",
        "여러제품추천(주제별)": "주제 도입 → 고민별 대주제 → 제품 소개 → 종합 추천 (★구체 금액·효능 우열 단정 금지, 상대적 가성비 비교는 허용)",
        "증상·성분정보": "증상 공감 → 원인 → 성분/제품 → 주의사항",
    }
    kw_str = ', '.join(keywords) if isinstance(keywords, list) else ', '.join(
        k for g in keywords.values() for k in g)
    prompt = f"""당신은 20년차 헬스케어 마케터 겸 네이버 블로그 SEO 전문가입니다.

확정 제목: {title}
주제: {product_name} | 유형: {post_type}
키워드: {kw_str}
기본 구조 틀: {type_guide.get(post_type,'')}
PDF 샘플: {sample_pdf(pdf_text, 1500)}

위 '확정 제목'의 방향과 독자 훅에 딱 맞는 섹션 구조를 설계하세요.
- 제목이 던진 질문/약속을 본문이 단계적으로 풀어주는 흐름으로
- 섹션명은 독자 궁금증·혜택 질문형으로 ("하루 몇 번 발라요?", "어떤 분께 잘 맞나요?")
- 글쓴이 시점("1. 등장배경") 금지, 번호 없이

JSON만 출력:
{{"sections":[{{"name":"섹션명","content_guide":"가이드","estimated_length":"중간"}}],"key_emphasis":["강조1","강조2"]}}
sections 4~6개. estimated_length: 짧음/중간/길게"""
    return call_json(prompt, 2500)


def build_write_prompt(product_name, post_type, pdf_text, keywords, title, sections, memo, category="일반의약품"):
    memo_str = f"\n약사 현장 메모 (자연스럽게 녹여주세요): {memo}" if memo else ""
    sections_str = json.dumps(sections, ensure_ascii=False, indent=2)

    # 혼합 카테고리는 제품별 상세 정보로 규칙 생성
    if category == "혼합":
        product_info = extract_product_info(pdf_text)
        prod_detail = "\n".join(
            f"  - {p['name']}: {p['category']} → {'허가된 효능·효과 기준, 의약품 규정 적용' if p['category']=='일반의약품' else ('인정된 기능성 기준, 건기식 규정 적용' if p['category']=='건강기능식품' else '허가된 사용목적 기준, 의료기기법 적용')}"
            for p in product_info
        )
        cat_rule = f"""[제품 종류: 혼합 - 제품별 카테고리가 다릅니다]
{prod_detail}

★ 절대 준수 사항:
- 각 제품 소개 전에 (일반의약품), (건강기능식품), (의료기기) 태그 반드시 표기
- 카테고리가 다른 제품들을 동등한 기준으로 비교하지 마세요
  예: "A는 허가된 의약품이고, B는 인정된 기능성 건강기능식품입니다" → 먼저 구분 후 설명
- 의약품에는 '효능·효과', 건기식에는 '기능성', 의료기기에는 '사용 목적·기능' 용어 사용
- 같은 증상에 대해 의약품·건기식을 동등하게 나열하는 표현 금지"""
    else:
        category_rules = {
            "일반의약품": """[제품 종류: 일반의약품]
- "효능·효과"는 PDF에 허가된 내용만 기술. 임의 추가 금지
- 제품명 옆 (일반의약품) 반드시 표기
- 질병 치료·예방 단정 표현 금지 → "~에 사용하도록 허가된 약입니다" 형태 사용
- 용법·용량은 허가사항 그대로 정확히 기재""",
            "건강기능식품": """[제품 종류: 건강기능식품]
- "효능·효과" 용어 사용 금지 → 반드시 "기능성"으로 표기
- 인정된 기능성 범위 내에서만 작성
- 질병 예방·치료 표현 절대 금지
- 제품명 옆 (건강기능식품) 반드시 표기
- "~기능성을 도와줄 수 있어요" 형태 권장""",
            "의료기기": """[제품 종류: 의료기기]
- 제품명 옆 (의료기기) 반드시 표기
- 허가된 사용 목적·기능 범위 내에서만 작성
- "효능·효과", "치료", "질병 예방" 표현 금지 → "사용 목적", "기능" 용어 사용
- 의료기기법 광고 기준 준수. 과도한 효과 주장 금지""",
        }
        cat_rule = category_rules.get(category, category_rules["일반의약품"])

    return f"""당신은 새종로약국의 약사입니다. 네이버 블로그 글 본문을 작성해주세요.

[기본 정보]
제품명/주제: {product_name} | 유형: {post_type} | 제품 종류: {category}
제목: {title}
키워드: {', '.join(keywords)}

{cat_rule}

[글 구조]
{sections_str}

[PDF 원문 - 팩트 근거, 각 제품 자료 정확히 구분해서 사용]
{sample_pdf(pdf_text, 8000)}
{memo_str}

[면책 문구 - 글 맨 앞에 그대로]
{DISCLAIMER}

[독자 참여·마케팅 규칙 ★핵심★]
1. 첫 문장은 독자가 "나 이야기네" 느끼는 구체적 상황으로 시작
   좋은 예: "여름만 되면 흰 옷을 꺼내지 못하셨나요?", "퇴근할 때마다 다리가 돌덩이처럼 무거우신 분들 있으시죠?"
   나쁜 예: "오늘 소개할 제품은 ○○입니다"
2. 정보보다 독자 변화를 먼저 말하기
   나쁜 예: "이 성분은 정맥 혈관 벽을 강화합니다"
   좋은 예: "이 성분 덕분에 퇴근 후 다리 무거움이 한결 나아지셨다는 분들이 많으세요"
3. 각 섹션 마지막은 다음 섹션으로 자연스럽게 이어지는 한 줄로 끝내기
4. 수치 적극 활용 (3일, 일주일, 20%, 600mg) → 신뢰도↑
5. 약국 독점·전문성 강조
   - 처방전 없이 약국에서 바로 구입 가능한 경우 반드시 언급
   - "약사가 직접 고르고 취급하는" 표현 자연스럽게 삽입
6. 약사 1인칭은 구체적 현장 경험으로
   나쁜 예: "제가 써봤는데 좋았어요"
   좋은 예: "상담할 때 이 제품 찾으시는 분들이 여름마다 확 늘어나요"
7. 증상·체성분 관련 글이면 새종로약국 강점(인바디 770S 체성분 측정, 다국어 상담 등)을
   1회 정도 자연스럽게 녹일 수 있음 (모든 글에 억지로 넣지 말 것)

[★★★ 글쓰기 형식 - 이것이 가장 중요합니다 ★★★]

이 블로그의 글은 아래 예시처럼 "시를 쓰듯" 짧은 줄로 끊어 써야 합니다.
긴 문단으로 설명하지 마세요. 모든 문장은 짧게, 줄바꿈으로 호흡을 만드세요.

▼ 반드시 이 결과 서식 태그를 따르세요 (아래는 실제 발행 예시):

---
[도입부]올여름,
땀과 기력 걱정 없이 보내는 법[/도입부]

여름이 다가오면 몸이 먼저 알아채요.

[손글씨]조금만 움직여도 땀이 줄줄 흐르고,
분명 잠도 잤는데 아침부터 기운이 없고,
물을 마셔도 목은 계속 마른 것 같고.[/손글씨]

더위 속에서 땀과 기력을 함께 잃어가는 느낌,
여름마다 겪으시는 분들 정말 많으세요.

저도 매년 이맘때면
"올 여름엔 좀 편하게 보내셨으면" 하는 마음으로
진열장을 다시 한번 정리하게 되더라고요.

[노란형광펜]땀 관리부터 기력 보충까지[/노란형광펜],
제가 직접 챙겨두는
여름 관리템들을 소개해드릴게요. 😊

[소제목]💧 뽀송한 여름 | 다한증 관리[/소제목]

봄이 끝나고 더위가 시작될 무렵,
다한증 관련 제품을 찾으시는 분들이 눈에 띄게 늘어요.

처방전 없이 구입할 수 있는 다한증 치료제,
주성분은 크게 두 가지로 나뉘어요.

[파랑]염화알루미늄 계열[/파랑]은 겨드랑이·손·발에,
[파랑]글리코피롤레이트 계열[/파랑]은 얼굴에 사용해요.
---

▼ 이런 형식은 절대 금지:

---
여름철에는 다한증으로 고생하시는 분들이 많습니다. 다한증은 염화알루미늄 계열과 글리코피롤레이트 계열로 나뉘며, 각각 적용 부위가 다릅니다. 오늘은 새종로약국에서 취급하는 다한증 치료제를 소개해드리겠습니다.
---

[구체적 글쓰기 규칙]
1. 문장 하나 = 한 줄 (또는 두 줄 이내)
2. 2~3문장 쓰면 빈 줄 하나
3. 독자 상황 묘사는 각 상황을 한 줄씩 나열 ("~하고, / ~하고, / ~한 것 같고.")
4. 정보 전달도 짧게 끊어서
   좋은 예: "주성분은 크게 두 가지로 나뉘어요.\n\n염화알루미늄 계열은 겨드랑이·손·발에,\n글리코피롤레이트 계열은 얼굴에 사용해요."
   나쁜 예: "주성분은 크게 두 가지로 나뉘는데, 염화알루미늄 계열은 겨드랑이·손·발에 사용하고 글리코피롤레이트 계열은 얼굴에 사용합니다."
5. 용법·용량은 짧게 끊어서 한 줄씩
6. 섹션 소제목은 [소제목]윗줄 | 아랫줄[/소제목] 포스트잇 박스로
7. 약사 현장 멘트는 자연스럽게 1~2줄로

[서식 태그 적용 규칙 ★중요★ - 위 예시처럼 본문에 직접 삽입]
- 글 맨 처음 후킹 문구 1곳 → [도입부]...[/도입부] (나눔명조, 두 줄까지)
- 독자의 증상·상황 감성 묘사 1~2곳 → [손글씨]...[/손글씨] (다시시작해 폰트+파란색, 한 줄씩)
- 각 섹션 머리의 소제목 → [소제목]이모지+핵심어 | 부제[/소제목]
- 글 전체 핵심어·결론 1~2곳 → [노란형광펜], 보조 키워드 → [파란형광펜] (서로 다른 줄)
- 성분명·함량·수치 → [파랑] (형광펜과 구분)
- 주의·금기·부작용 → [빨강] / ⚠️
- 기본 본문은 태그 없이 (나눔고딕). 태그는 꼭 필요한 곳에만, 한 구절에 중복 금지.

[스타일]
- 말투: 친근한 존댓말 (~이거나, ~이셨을 거예요, ~드립니다, ~이에요, ~있어요)
- 제품명 옆 분류: (일반의약품) / (건강기능식품) / (의료기기)
- 용법·용량: ✅ 기호로 짧게 한 줄씩
- 주의사항: ⚠️ / [빨강]...[/빨강]
- 이모지 1~2개만, 포인트에만
- 하이픈(-) 사용, 대시(—) 절대 금지

[비교 있을 때]
- 표([표시작]...[표끝]) 사용
- 표 앞뒤로 짧은 설명 한 줄씩

[신상소개 특별 규칙]
- 짧고 임팩트 있게. 학술 기전 설명 최소화
- 같은 내용 반복 금지

[서식 태그]
{FORMAT_TAG_GUIDE}

[절대 금지]
- 긴 문단 (3줄 이상 이어지는 설명) 금지
- PDF에 없는 효능·효과 추가 금지
- 단정 표현 금지 (최고, 탁월, 100%, 확실히 등) → "~것으로 알려져 있습니다" 식 완화 표현
- 글 맨 끝에 약국 안내 쓰지 마세요 (시스템이 자동 삽입)
- 대시(—) 절대 금지
- 군더더기·반복·빈 말 금지

[약사법 광고 컴플라이언스 - 절대 준수]
- 구체적인 금액(직접 가격) 표기 금지 (예: "12,000원", "9,900원", "₩15000" 등 숫자 금액 금지)
- 단, 상대적 가격·가성비 비교는 허용
  허용 예: "오리지널 제품보다 가격 부담이 덜한 편", "국내 제약사 제품이 더 합리적인 선택",
           "유효성분과 함량이 동일한데 가격 부담은 덜한 제품을 찾으시는 분이 많아요"
- 오리지널-제네릭(국내 제약사) 관계, 유효성분·함량 동등성은 사실대로 비교·안내 가능
  예: "오리지널인 드리클로와 유효성분(염화알루미늄) 함량이 동일한 국내 제품으로는 ○○, △△가 있어요"
- 제품 간 효능·효과의 직접 우열 단정은 금지
  금지 예: "A가 B보다 효과가 더 좋습니다", "B보다 A가 더 빠르게 작용합니다"
  허용 예: "A는 에탄올이 없어 자극이 적은 편", "유효성분 함량이 같아 비슷한 효과를 기대할 수 있어요"
- 제품비교 가능 항목: 성분 구성·함량(동등성 포함), 농도, 제형, 사용감, 적응증 범위, 용법·편의성, 상대적 가격·가성비
- 제품비교 불가 항목: 효능·효과의 우열 단정, 구체적 금액(직접 가격), 치료 속도 우열, 효과 크기 우열"""


def review_post(content, pdf_text, category="일반의약품"):
    cat_check = {
        "일반의약품": "8. 건기식 용어('기능성') 사용 여부 (의약품에는 '효능·효과' 사용 필수)",
        "건강기능식품": "8. 의약품 용어('효능·효과') 사용 여부 → '기능성'으로 수정 필요\n9. 질병 예방·치료 표현 ('~에 효과', '~을 치료' 등) → 건기식에 사용 불가",
        "의료기기": "8. '효능·효과', '치료', '질병 예방' 표현 사용 여부 → '사용 목적', '기능'으로 수정 필요",
        "혼합": "8. 제품별 카테고리 구분 없이 혼용된 표현이 있는지\n9. 의약품에 건기식/의료기기 용어 혼용, 건기식에 의약품/의료기기 용어 혼용 여부",
    }.get(category, "")

    # 혼합 글은 어느 제품이 무슨 카테고리인지 검수 AI에 알려줘야 제품 단위 검증이 가능
    mix_map = ""
    if category == "혼합":
        info = extract_product_info(pdf_text)
        if info:
            mix_map = "\n[제품별 카테고리 - 이 기준으로 용어 검증]\n" + "\n".join(
                f"  - {p['name']}: {p['category']} "
                f"({'효능·효과' if p['category']=='일반의약품' else ('기능성' if p['category']=='건강기능식품' else '사용목적·기능')} 용어 사용)"
                for p in info)

    prompt = f"""약국 블로그 컴플라이언스 검수 전문가입니다.
제품 종류: {category}{mix_map}

[검수 대상]
{content}

[PDF 팩트 기준 - 각 제품 구분선 기준으로 사실 확인]
{sample_pdf(pdf_text, 2500)}

[검수 항목]
1. 과장·단정 표현 (최고, 탁월, 확실히, 100% 등)
2. PDF에 없는 효능·기능성 주장
3. 면책 문구 누락
4. 대시(—) 사용
5. 용법·용량 오류
6. 구체적 금액(직접 가격) 표기 (예: "12,000원", "₩9900") → 차단
   ※ "더 합리적인 가격", "가성비", "오리지널보다 부담 덜한" 같은 상대적 비교는 허용(위반 아님)
7. 제품 간 직접 효능·효과 우열 단정 ("A가 B보다 효과 좋다" 등)
   ※ "유효성분 함량이 동일" 같은 사실 기술은 허용(위반 아님)
{cat_check}

[통과 기준]
- 6·7번, 카테고리별 항목, hard_blocks(전문약·효능 날조·면책문구 완전 누락)가 없으면 pass=true
- 구체 금액(직접 가격)·효능 우열 단정·카테고리 혼용은 hard_blocks으로 처리

JSON만 출력:
{{"pass":true,"hard_blocks":[],"auto_fixable":[{{"issue":"설명","original":"원문","fixed":"수정"}}],"human_review":[{{"issue":"설명","original":"문장"}}]}}
original은 글에 실제 있는 문장 그대로."""
    return call_json(prompt, 3000, model=MODEL_MAIN)


def gen_tags(product_name, post_type, keywords):
    prompt = f"""네이버 블로그 해시태그 전문가입니다.
주제: {product_name} | 유형: {post_type} | 키워드: {', '.join(keywords)}

[구성]
- 제품명·성분 관련
- 증상·효능 관련
- 약국 브랜드: 새종로약국, 종로5가약국, 종로약국, 종로약국추천
- 지역: 광장시장, 종로5가, 도매약
- 서비스: 약국상담, 온누리상품권, 모바일온누리상품권, 약국일요일, 재생크림

15~20개. # 포함. 띄어쓰기 없이.
JSON만: {{"tags":["#태그1","#태그2"]}}"""
    return call_json(prompt, 1000).get("tags", [])


def gen_photo_guide(product_name, post_type, sections):
    photos = [{"section":"대표 이미지",
               "description":f"{product_name} 제품을 약국 진열대 배경으로 단독 촬영. 정면 라벨 선명하게.",
               "tip":"진열대 중간 높이에서 약간 아래 앵글, 자연광+플래시 없이."}]
    for s in sections:
        n = s["name"]
        if any(k in n for k in ["성분","효능","함량","디오스민","주성분"]):
            photos.append({"section":n,
                           "description":"제품 박스 뒷면·옆면 성분·함량 표기 클로즈업.",
                           "tip":"스마트폰 접사 모드, 팔꿈치 고정해서 흔들림 방지."})
        elif any(k in n for k in ["복용","용법","사용","방법","몇 번"]):
            photos.append({"section":n,
                           "description":"제품 + 물컵 배치, 약사 손이 약 꺼내는 자연스러운 장면.",
                           "tip":"투명 유리컵 사용, 블리스터에서 약 꺼내는 순간 촬영."})
        elif any(k in n for k in ["비교","추천","선택","골라","맞는"]):
            photos.append({"section":n,
                           "description":"비교 제품들을 진열대에 나란히, 주인공 제품을 살짝 앞으로.",
                           "tip":"뒤에서 광각으로 전체를 담고, 주인공만 앞으로 빼면 자연스럽게 시선 집중."})
        elif any(k in n for k in ["주의","부작용","금기","꼭"]):
            photos.append({"section":n,
                           "description":"첨부문서(설명서) 카운터에 펼쳐놓고 박스와 함께 위에서 촬영.",
                           "tip":"자연광에서 촬영, 텍스트 안 읽혀도 설명서 존재 자체가 신뢰감."})
        else:
            photos.append({"section":n,
                           "description":f"{product_name} 제품 약국 배경으로 자연스럽게 배치.",
                           "tip":"'새종로약국 건강이야기' 워터마크 여백을 위쪽에 두고 촬영."})
    photos.append({"section":"마무리 시그니처",
                   "description":"약국 간판 배경에서 약사가 제품 들고 선 시그니처 컷.",
                   "tip":"낮 시간대 자연광, 간판 글자 선명하게."})
    return {"photos": photos}


# ══════════════════════════════════════════════════
# 세션 초기화
# ══════════════════════════════════════════════════
if "step" not in st.session_state:
    st.session_state.step = 0


# ══════════════════════════════════════════════════
# 사이드바: API 키 + 뒤로가기
# ══════════════════════════════════════════════════
with st.sidebar:
    st.markdown("### ⚙️ 설정")
    st.session_state.api_key = st.text_input(
        "Claude API 키", type="password",
        value=st.session_state.get("api_key",""),
        help="sk-ant-... 로 시작하는 키")

    st.divider()
    st.markdown("**이미 지난 단계로 이동**")
    step_labels = ["입력", "키워드", "제목→구조", "작성", "완성"]
    cur = st.session_state.step
    for i, label in enumerate(step_labels):
        if i < cur:
            if st.button(f"↩ {label}", key=f"back_{i}", use_container_width=True):
                st.session_state.step = i
                st.rerun()
        else:
            st.caption(f"{'▶' if i==cur else '○'} {label}")

    st.divider()
    if st.button("🔄 처음부터 다시", use_container_width=True):
        key = st.session_state.get("api_key","")
        st.session_state.clear()
        st.session_state.api_key = key
        st.session_state.step = 0
        st.rerun()


# API 키 없으면 중단
if not st.session_state.get("api_key"):
    st.warning("⬅️ 왼쪽 사이드바에 Claude API 키를 먼저 입력해주세요.")
    st.stop()


# ══════════════════════════════════════════════════
# 헤더 + 스테퍼
# ══════════════════════════════════════════════════
st.markdown("## 🏥 새종로약국 블로그 자동화")
render_stepper(st.session_state.step)


# ══════════════════════════════════════════════════
# STEP 0 · 기본 입력
# ══════════════════════════════════════════════════
if st.session_state.step == 0:
    st.markdown("### 어떤 글을 쓸까요?")

    # 글 유형 카드 선택
    cols = st.columns(2)
    type_icons = {"신상소개":"🆕","제품비교(2~3개)":"⚖️","여러제품추천(주제별)":"📦","증상·성분정보":"💊"}
    for i, pt in enumerate(POST_TYPES):
        with cols[i % 2]:
            selected = st.session_state.get("post_type") == pt
            border = "2px solid #1565c0" if selected else "1px solid #e0e0e0"
            bg = "#e8f0fe" if selected else "#fff"
            if st.button(
                f"{type_icons[pt]} **{pt}**\n\n_{TYPE_DESC[pt]}_",
                key=f"type_{i}",
                use_container_width=True,
                type="primary" if selected else "secondary",
            ):
                st.session_state.post_type = pt
                st.rerun()

    if not st.session_state.get("post_type"):
        st.info("위에서 글 유형을 선택해주세요.")
        st.stop()

    st.divider()

    # 주제명 (글 전체 제목용)
    product_name = st.text_input(
        "글 주제 / 제목 키워드",
        value=st.session_state.get("product_name",""),
        placeholder="예: 한미치쏙정 / 여름 다한증 관리템 / 피부영양제 비교")

    pt = st.session_state.post_type
    multi = pt in ["제품비교(2~3개)", "여러제품추천(주제별)"]

    # PDF 업로드
    if multi:
        st.info("📎 비교할 제품마다 PDF를 올려주세요. 업로드 후 각 제품의 이름과 종류를 확인해주세요.")
    uploaded = st.file_uploader(
        "제품 설명서 PDF (여러 개 가능)",
        type=["pdf"],
        accept_multiple_files=True,
        help="약학정보원 등에서 받은 텍스트 PDF를 올려주세요.")

    # 제품별 이름 + 종류 입력
    CATEGORIES = ["일반의약품", "건강기능식품", "의료기기"]
    CAT_ICONS  = {"일반의약품":"💊", "건강기능식품":"🌿", "의료기기":"🩺"}
    CAT_DESC   = {
        "일반의약품": "허가된 효능·효과 범위 내 작성. 의약품 광고 심의 기준 적용.",
        "건강기능식품": "인정된 기능성 범위 내 작성. 질병 예방·치료 표현 금지.",
        "의료기기": "허가된 사용 목적·기능 범위 내 작성. 의료기기법 광고 기준 적용.",
    }

    product_list = []  # [{name, category}, ...]

    if uploaded:
        st.markdown("**📋 제품 정보 확인** (이름은 수정 가능, 종류를 정확히 선택해주세요)")
        for i, f in enumerate(uploaded):
            # 파일명에서 확장자 제거해서 기본 제품명으로
            default_name = re.sub(r'\.(pdf|PDF)$', '', f.name)
            with st.container(border=True):
                c1, c2 = st.columns([3, 1])
                with c1:
                    pname = st.text_input(
                        f"제품명 {i+1}",
                        value=st.session_state.get(f"prod_name_{i}", default_name),
                        key=f"prod_name_{i}",
                        label_visibility="collapsed",
                        placeholder=f"제품명 {i+1}")
                with c2:
                    prev_cat = st.session_state.get(f"prod_cat_{i}", "일반의약품")
                    if prev_cat not in CATEGORIES: prev_cat = "일반의약품"
                    pcat = st.selectbox(
                        f"종류 {i+1}",
                        CATEGORIES,
                        index=CATEGORIES.index(prev_cat),
                        key=f"prod_cat_{i}",
                        label_visibility="collapsed",
                        format_func=lambda x: f"{CAT_ICONS[x]} {x}")
                st.caption(f"💡 {CAT_DESC[pcat]}")
            product_list.append({"name": pname, "category": pcat, "file_index": i})

        # 혼합 여부 자동 판별
        cats = list(set(p["category"] for p in product_list))
        if len(cats) == 1:
            overall_category = cats[0]
        else:
            overall_category = "혼합"
            cat_names = ", ".join(cats)
            st.warning(f"⚠️ 혼합 글: {cat_names} - 각 제품 기준이 다르게 적용됩니다.")

    st.write("")
    if st.button("▶️ 분석 시작", type="primary", use_container_width=True):
        if not product_name or not uploaded:
            st.error("글 주제와 PDF를 모두 입력해주세요.")
        elif not product_list:
            st.error("제품 정보를 입력해주세요.")
        else:
            try:
                with st.spinner("PDF 파싱 + 상위글 분석 중..."):
                    pdf_text, blocked = parse_pdfs_with_info(uploaded, product_list)
                    if pdf_text is None:
                        st.error(f"❌ '{blocked}'이(가) 전문의약품으로 감지되어 차단되었습니다.")
                        st.stop()
                    analysis = analyze_posts(product_name, pt, pdf_text)
            except Exception as e:
                st.error(f"분석에 실패했어요. 잠시 후 다시 시도해주세요.\n\n(원인: {e})")
                st.stop()
            if not analysis.get("keywords"):
                st.error("키워드 분석 결과가 비어 있어요. ‘분석 시작’을 다시 눌러주세요.")
                st.stop()
            st.session_state.update({
                "product_name": product_name,
                "product_category": overall_category,
                "product_list": product_list,
                "pdf_text": pdf_text,
                "analysis": analysis,
                "step": 1,
            })
            st.rerun()


# ══════════════════════════════════════════════════
# STEP 1 · 키워드 선택
# ══════════════════════════════════════════════════
elif st.session_state.step == 1:
    st.markdown(f"### 🔑 키워드 선택 — *{st.session_state.product_name}*")
    analysis = st.session_state.analysis

    # keywords가 dict(분류형)인지 list(구버전)인지 처리
    raw_kws = analysis.get("keywords", [])
    if isinstance(raw_kws, dict):
        kw_groups = raw_kws  # {"상위":[...], "롱테일":[...], "차별화":[...]}
    else:
        # 구버전 flat list → 임시 분류
        kw_groups = {"상위": raw_kws[:4], "롱테일": raw_kws[4:8], "차별화": raw_kws[8:]}

    # 전체 키워드 flat list (인덱스용)
    all_kws = []
    for g in kw_groups.values():
        all_kws.extend(g)

    # 전체선택/해제
    col_a, col_b, _ = st.columns([1,1,4])
    with col_a:
        if st.button("✅ 전체 선택", use_container_width=True):
            for i in range(len(all_kws)): st.session_state[f"kw_{i}"] = True
            st.rerun()
    with col_b:
        if st.button("☐ 전체 해제", use_container_width=True):
            for i in range(len(all_kws)): st.session_state[f"kw_{i}"] = False
            st.rerun()

    # 분류별 체크박스
    group_labels = {
        "상위":    ("🔍 상위 키워드", "검색량 많은 키워드"),
        "롱테일":  ("📌 롱테일 키워드", "구체적 상황·고민이 담긴 키워드"),
        "차별화":  ("✨ 차별화 키워드", "다른 블로그에 없는 독창성 키워드"),
    }
    selected_keywords = []
    idx = 0
    for group_key, kws in kw_groups.items():
        label, desc = group_labels.get(group_key, (group_key, ""))
        st.markdown(f"**{label}** <span style='color:#888;font-size:0.8rem'>{desc}</span>", unsafe_allow_html=True)
        cols = st.columns(2)
        for kw in kws:
            with cols[idx % 2]:
                default = st.session_state.get(f"kw_{idx}", True)
                if st.checkbox(kw, value=default, key=f"kw_{idx}"):
                    selected_keywords.append(kw)
            idx += 1
        st.write("")

    # 차별화/전문성 포인트
    with st.expander("✨ 차별화 포인트 & 💊 약국 전문성 보기"):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**차별화 포인트**")
            for d in analysis.get("differentiation", []): st.markdown(f"- {d}")
        with col2:
            st.markdown("**약국 전문성**")
            for p in analysis.get("pharmacy_points", []): st.markdown(f"- {p}")

    st.divider()
    st.markdown("**📝 약사 현장 메모** (선택 — 글에 녹아들 차별화 포인트)")
    memo = st.text_area("약사 현장 메모",
        value=st.session_state.get("pharmacist_memo",""),
        placeholder="예: 디오스민 600mg이라 하루 한 번만 먹으면 돼서 편하다고 다들 좋아하세요.",
        label_visibility="collapsed", height=80)

    st.write("")
    if st.button("▶️ 제목 후보 만들기", type="primary", use_container_width=True):
        if not selected_keywords:
            st.error("키워드를 최소 1개 선택해주세요.")
        else:
            # 제목은 키워드에만 의존 → 키워드 동일하면 재사용 (토큰 절약)
            new_sig = tuple(selected_keywords)
            if new_sig != st.session_state.get("title_sig") or "title_candidates" not in st.session_state:
                try:
                    with st.spinner("제목 후보 만드는 중..."):
                        titles = gen_titles(
                            st.session_state.product_name, st.session_state.post_type,
                            st.session_state.pdf_text, selected_keywords, analysis)
                except Exception as e:
                    st.error(f"제목 생성에 실패했어요. 다시 시도해주세요.\n\n(원인: {e})")
                    st.stop()
                cands = titles.get("title_candidates", [])
                if not cands:
                    st.error("제목 결과가 비어 있어요. ‘제목 후보 만들기’를 다시 눌러주세요.")
                    st.stop()
                # 약국명 누락 시 보강 (모델이 빠뜨려도 보장)
                def _ensure_pharmacy(t):
                    t = (t or "").strip()
                    if "새종로약국" in t or "종로5가역 약국" in t:
                        return t
                    return t.rstrip(" |·-") + " | 새종로약국"
                cands = [_ensure_pharmacy(t) for t in cands]
                st.session_state.title_candidates = cands
                st.session_state.title_sig = new_sig
                # 키워드가 바뀌었으니 이전 제목·구조 흔적 제거
                for k in ["sections", "key_emphasis", "structure_title_sig", "final_title",
                          "title_radio", "custom_title"]:
                    st.session_state.pop(k, None)
            else:
                st.toast("키워드가 그대로라 기존 제목을 재사용했어요. (토큰 절약)")
            st.session_state.update({
                "selected_keywords": selected_keywords,
                "pharmacist_memo": memo,
                "step": 2,
            })
            st.rerun()


# ══════════════════════════════════════════════════
# STEP 2 · 제목 선택 → 그 제목으로 구조 설계 → 편집
# ══════════════════════════════════════════════════
elif st.session_state.step == 2:
    st.markdown(f"### 📝 제목 선택 — *{st.session_state.product_name}*")
    st.caption("제목을 먼저 확정하면, 그 제목에 딱 맞는 글 구조를 설계해드려요.")

    # ── 1) 제목 선택 ──
    title_opts = st.session_state.get("title_candidates") or [st.session_state.product_name]
    title_choice = st.radio("제목 후보", title_opts,
                            label_visibility="collapsed", key="title_radio")
    custom = st.text_input("또는 직접 입력 (입력 시 우선)", key="custom_title")
    current_title = custom.strip() if custom.strip() else title_choice
    st.caption(f"확정 제목: **{current_title}**")

    # 현재 제목으로 이미 구조가 설계돼 있는지
    structure_ready = (st.session_state.get("structure_title_sig") == current_title
                       and bool(st.session_state.get("sections")))

    st.divider()

    # ── 2) 이 제목으로 구조 설계 (제목이 바뀌면 다시 설계) ──
    if not structure_ready:
        if st.session_state.get("sections") and st.session_state.get("structure_title_sig") != current_title:
            st.info("제목이 바뀌었어요. 새 제목에 맞춰 구조를 다시 설계해주세요.")
        if st.button("▶️ 이 제목으로 구조 설계", type="primary", use_container_width=True):
            try:
                with st.spinner("제목에 맞는 글 구조 설계 중..."):
                    result = design_sections(
                        st.session_state.product_name, st.session_state.post_type,
                        st.session_state.pdf_text, st.session_state.selected_keywords,
                        current_title)
            except Exception as e:
                st.error(f"구조 설계에 실패했어요. 다시 시도해주세요.\n\n(원인: {e})")
                st.stop()
            secs = result.get("sections", [])
            if not secs:
                st.error("구조 결과가 비어 있어요. 다시 시도해주세요.")
                st.stop()
            st.session_state.sections = secs
            st.session_state.key_emphasis = result.get("key_emphasis", [])
            st.session_state.structure_title_sig = current_title
            st.session_state.final_title = current_title
            # 섹션 편집 위젯 key 초기화
            for j in range(30):
                for s in ["name","len","guide"]: st.session_state.pop(f"sec_{s}_{j}", None)
            st.rerun()
        st.stop()  # 구조가 생기기 전엔 아래 편집·작성 UI를 숨김

    # ── 3) 구조 편집 (구조 설계 완료 후) ──
    st.success(f"✅ '{current_title}'에 맞춰 {len(st.session_state.sections)}개 섹션을 설계했어요.")

    with st.expander(f"📋 글 구조 편집 ({len(st.session_state.sections)}개 섹션)", expanded=True):
        sections = st.session_state.sections
        delete_idx = None
        move = None  # ("up"|"down", index)

        def _clear_sec_keys(n):
            for j in range(n + 2):
                for s in ["name","len","guide"]: st.session_state.pop(f"sec_{s}_{j}", None)

        for i, sec in enumerate(sections):
            with st.container(border=True):
                st.caption(f"{i+1}번째 섹션")
                top = st.columns([5, 1, 1, 1])
                with top[0]:
                    new_name = st.text_input("섹션명", value=sec["name"], key=f"sec_name_{i}")
                with top[1]:
                    st.write(""); st.write("")
                    if st.button("⬆️", key=f"sec_up_{i}", help="위로 이동", disabled=(i == 0)):
                        move = ("up", i)
                with top[2]:
                    st.write(""); st.write("")
                    if st.button("⬇️", key=f"sec_down_{i}", help="아래로 이동", disabled=(i == len(sections)-1)):
                        move = ("down", i)
                with top[3]:
                    st.write(""); st.write("")
                    if st.button("🗑️", key=f"sec_del_{i}", help="삭제"): delete_idx = i
                b1, b2 = st.columns([2, 6])
                with b1:
                    opts = ["짧음","중간","길게"]
                    curr = sec.get("estimated_length","중간")
                    if curr not in opts: curr = "중간"
                    new_len = st.selectbox("분량", opts, index=opts.index(curr), key=f"sec_len_{i}")
                with b2:
                    new_guide = st.text_input("내용 가이드",
                        value=sec.get("content_guide",""), key=f"sec_guide_{i}")
                sections[i] = {"name":new_name, "content_guide":new_guide, "estimated_length":new_len}

        if delete_idx is not None:
            st.session_state.sections.pop(delete_idx)
            _clear_sec_keys(len(sections))
            st.rerun()

        if move is not None:
            direction, idx = move
            j = idx - 1 if direction == "up" else idx + 1
            secs = st.session_state.sections
            secs[idx], secs[j] = secs[j], secs[idx]
            _clear_sec_keys(len(secs))
            st.rerun()

        if st.button("➕ 섹션 추가", use_container_width=True):
            st.session_state.sections.append({"name":"새 섹션","content_guide":"","estimated_length":"중간"})
            st.rerun()

    st.write("")
    if st.button("✍️ 글 작성 시작", type="primary", use_container_width=True):
        final_title = current_title
        new_sig = (final_title,
                   json.dumps(st.session_state.sections, ensure_ascii=False),
                   st.session_state.get("pharmacist_memo",""))
        if new_sig != st.session_state.get("step2_sig"):
            for k in ["draft","review_done","final_content","human_review",
                      "hard_blocks","all_fixes","photo_guide","tags"]:
                st.session_state.pop(k, None)
            st.session_state.step2_sig = new_sig
        st.session_state.final_title = final_title
        st.session_state.step = 3
        st.rerun()


# ══════════════════════════════════════════════════
# STEP 3 · 작성 + 검수 (실시간)
# ══════════════════════════════════════════════════
elif st.session_state.step == 3:
    st.markdown(f"### ✍️ 작성 & 검수 — *{st.session_state.final_title}*")

    if "final_title" not in st.session_state:
        st.warning("제목이 없습니다. 제목·구조 단계로 돌아갑니다.")
        st.session_state.step = 2; st.rerun()

    if "draft" not in st.session_state:
        st.markdown("**글 작성 중...**")
        ph = st.empty()
        prompt = build_write_prompt(
            st.session_state.product_name, st.session_state.post_type,
            st.session_state.pdf_text, st.session_state.selected_keywords,
            st.session_state.final_title, st.session_state.sections,
            st.session_state.get("pharmacist_memo",""),
            st.session_state.get("product_category","일반의약품"))
        try:
            draft = stream_text(prompt, ph)
        except Exception as e:
            st.error(f"글 작성에 실패했어요. 다시 시도해주세요.\n\n(원인: {e})")
            st.stop()
        # 대시(—, –)는 기계적으로 하이픈으로 치환 (검수 토큰 절약)
        draft = draft.replace("—", "-").replace("–", "-")
        st.session_state.draft = draft
        st.rerun()

    else:
        with st.expander("📄 초안 보기", expanded=False):
            st.markdown(st.session_state.draft)

        if "review_done" not in st.session_state:
            st.markdown("**🔍 검수 진행 중...**")
            current  = st.session_state.draft
            all_fix  = []
            all_human= []
            all_block= []

            for attempt in range(3):
                with st.status(f"검수 {attempt+1}회차", expanded=True) as status:
                    try:
                        result = review_post(current, st.session_state.pdf_text,
                                            st.session_state.get("product_category","일반의약품"))
                    except Exception as e:
                        st.warning(f"검수 {attempt+1}회차 호출 실패 — 이번 회차는 건너뜁니다. (원인: {e})")
                        status.update(label=f"검수 {attempt+1}회차 - 오류", state="error")
                        break

                    if result.get("hard_blocks"):
                        for b in result["hard_blocks"]:
                            st.error(f"🚨 차단: {b}")
                        all_block.extend(result["hard_blocks"])
                        all_human = result.get("human_review",[])
                        status.update(label=f"검수 {attempt+1}회차 - 차단", state="error")
                        break

                    fixes = result.get("auto_fixable",[])
                    if fixes:
                        for fx in fixes:
                            orig = fx.get("original","")
                            if orig and orig in current:
                                current = current.replace(orig, fx.get("fixed",""), 1)
                                col1, col2 = st.columns(2)
                                with col1: st.caption(f"❌ {orig[:60]}...")
                                with col2: st.caption(f"✅ {fx.get('fixed','')[:60]}...")
                                all_fix.append(fx)
                        st.markdown(f"🔧 {len(fixes)}건 자동 수정")
                    else:
                        st.markdown("✅ 수정 없음")

                    all_human = result.get("human_review",[])
                    if result.get("pass"):
                        status.update(label=f"검수 {attempt+1}회차 ✅ 통과", state="complete")
                        break
                    else:
                        status.update(label=f"검수 {attempt+1}회차 완료", state="complete")
                        if attempt == 2: st.warning("최대 3회 도달")

            # 대시 재확인(자동수정으로 새로 들어왔을 경우 대비) + 구체 금액 deterministic 차단
            current = current.replace("—", "-").replace("–", "-")
            price_hits = PRICE_RE.findall(current)
            if price_hits:
                msg = f"구체적 금액(직접 가격) 표기 감지: {', '.join(h for h in price_hits[:5] if h)} — 직접 가격은 표기 불가"
                if msg not in all_block:
                    all_block.append(msg)

            # 약국 안내 강제 삽입
            final_content = current.rstrip() + "\n" + PHARMACY_FOOTER

            # 태그 생성
            with st.spinner("🏷️ 태그 생성 중..."):
                tags = gen_tags(st.session_state.product_name,
                                st.session_state.post_type,
                                st.session_state.selected_keywords)

            photo_guide = gen_photo_guide(st.session_state.product_name,
                                          st.session_state.post_type,
                                          st.session_state.sections)
            st.session_state.update({
                "final_content": final_content,
                "human_review":  all_human,
                "hard_blocks":   all_block,
                "all_fixes":     all_fix,
                "photo_guide":   photo_guide,
                "tags":          tags,
                "review_done":   True,
            })
            st.rerun()
        else:
            st.success("✅ 검수 완료!")
            if st.button("➡️ 결과 보기", type="primary", use_container_width=True):
                st.session_state.step = 4; st.rerun()


# ══════════════════════════════════════════════════
# STEP 4 · 완성 결과
# ══════════════════════════════════════════════════
elif st.session_state.step == 4:
    hard   = st.session_state.hard_blocks
    human  = st.session_state.human_review
    tags   = st.session_state.get("tags", [])

    # ── 발행 전 자가 점검 (API 호출 없이 기계적으로 확인) ──
    _content = st.session_state.get("final_content", "")
    _title   = st.session_state.get("final_title", "")
    _kws     = st.session_state.get("selected_keywords", [])

    # 키워드는 '단어 조합'이라 통째 매칭이 아니라 단어 단위 포함률로 본다
    full   = [k for k in _kws if kw_coverage(k, _content) >= 0.99]   # 모든 단어 포함
    partial= [k for k in _kws if 0.5 <= kw_coverage(k, _content) < 0.99]
    missing= [k for k in _kws if kw_coverage(k, _content) < 0.5]

    title_kw = _kws[0] if _kws else ""
    title_ok = (kw_coverage(title_kw, _title) >= 0.5) if title_kw else True

    # 빈 줄 없이 4문장 이상 이어지는 긴 문단 감지
    long_paras = []
    for para in re.split(r'\n\s*\n', _content):
        sents = [s for s in re.split(r'(?<=[.!?다요])\s', para.strip()) if s.strip()]
        if len(sents) >= 4:
            long_paras.append(para.strip()[:40])

    with st.expander("🧪 발행 전 자가 점검", expanded=bool(long_paras) or not title_ok or bool(missing)):
        st.caption("키워드는 통째가 아니라 '단어 단위'로 본문 포함 여부를 확인합니다.")
        st.markdown(f"- 키워드 단어 반영: **완전 {len(full)} / 부분 {len(partial)} / 거의없음 {len(missing)}** (총 {len(_kws)}개)")
        if partial:
            st.caption(f"🟡 부분 반영(일부 단어만): {', '.join(partial)}")
        if missing:
            st.caption(f"🔴 거의 없음(보강 권장): {', '.join(missing)}")
        st.markdown(f"- 제목 키워드 포함: {'✅ 포함' if title_ok else f'⚠️ 첫 키워드 “{title_kw}”의 핵심어가 제목에 부족'}")
        if long_paras:
            st.markdown(f"- ⚠️ 긴 문단(빈 줄 없이 4문장↑) {len(long_paras)}곳 — 짧게 끊어쓰기 권장")
            for p in long_paras[:3]:
                st.caption(f"📍 {p}...")
        else:
            st.markdown("- 문단 리듬: ✅ 긴 문단 없음")

    # 상태 배너
    if hard:
        st.error("🚨 차단 — 발행 불가")
        for b in hard: st.markdown(f"- {b}")
    elif human:
        st.warning("⚠️ 아래 항목을 확인한 후 발행하세요.")
    else:
        st.success("✅ 검수 통과 — 발행 준비 완료!")

    st.markdown(f"### {st.session_state.final_title}")
    st.divider()

    col_main, col_info = st.columns([3, 2])

    with col_main:
        # 편집 가능한 텍스트 영역
        edited_content = st.text_area(
            "📄 완성 원고 (직접 수정 가능)",
            value=st.session_state.final_content,
            height=520,
            key="editable_content",
        )
        # 수정된 내용을 session에 반영
        st.session_state.final_content = edited_content

        # 다운로드 (원고 + 태그)
        tags_line = " ".join(tags)
        download_data = (
            f"제목: {st.session_state.final_title}\n{'='*50}\n\n"
            f"{edited_content}\n\n{'='*50}\n[태그]\n{tags_line}"
        )
        st.download_button(
            "⬇️ 원고+태그 다운로드",
            data=download_data,
            file_name=f"{st.session_state.product_name}_{datetime.now():%Y%m%d_%H%M}_원고.txt",
            mime="text/plain",
            use_container_width=True,
        )

    with col_info:
        # 태그 표시
        if tags:
            st.markdown("**🏷️ 해시태그**")
            tags_html = "".join(f'<span class="tag-chip">{t}</span>' for t in tags)
            st.markdown(f'<div>{tags_html}</div>', unsafe_allow_html=True)
            st.text_area("복사용", " ".join(tags), height=80, label_visibility="collapsed")
            st.divider()

        # 사람 검수 필요 항목
        if human:
            st.markdown("**⚠️ 사람 확인 필요**")
            for item in human:
                if isinstance(item, dict):
                    st.markdown(f"- {item.get('issue','')}")
                    if item.get("original"):
                        st.caption(f"📍 {item['original']}")
                else:
                    st.markdown(f"- {item}")
            st.divider()

        # 자동 수정 내역
        fixes = st.session_state.get("all_fixes",[])
        if fixes:
            with st.expander(f"🔧 자동 수정 내역 ({len(fixes)}건)"):
                for fx in fixes:
                    st.caption(f"- {fx.get('issue','')}")
            st.divider()

        # 사진 가이드
        st.markdown("**📸 사진 가이드**")
        for p in st.session_state.photo_guide.get("photos",[]):
            with st.expander(f"📷 {p.get('section','')}"):
                st.markdown(p.get("description",""))
                st.caption(f"💡 {p.get('tip','')}")

    st.divider()
    if st.button("🔄 새 글 작성", use_container_width=True):
        key = st.session_state.get("api_key","")
        st.session_state.clear()
        st.session_state.api_key = key
        st.session_state.step = 0
        st.rerun()
