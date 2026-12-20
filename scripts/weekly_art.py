"""주간 콘텐츠 카드의 색과 그림. 그림은 모두 직접 그린 단순한 도형(SVG)이다."""

# 콘텐츠마다 한 가지 색 계열. dark = 표지·마지막 장, light = 본문 장.
THEMES = {
    "top5": {"dark": "#13233f", "dark_ink": "#ffffff", "dark_sub": "#b9c6dc", "accent": "#e8b64a",
             "light": "#f4f1ea", "ink": "#13233f", "sub": "#55607a", "line": "#ddd5c4", "soft": "#2a4068", "pop": "#e4572e"},
    "traffic": {"dark": "#0f5257", "dark_ink": "#ffffff", "dark_sub": "#b7d7d5", "accent": "#f4a340",
                "light": "#eaf3f2", "ink": "#0d3b3e", "sub": "#4a6b6c", "line": "#c5dcda", "soft": "#1d6d72", "pop": "#f4a340"},
    "deadline": {"dark": "#1f6b4f", "dark_ink": "#ffffff", "dark_sub": "#c4e0d2", "accent": "#f2c14e",
                 "light": "#eef5f0", "ink": "#143d2e", "sub": "#4d6a5c", "line": "#c6ddd0", "soft": "#2d8263", "pop": "#d9573a"},
    "weekend": {"dark": "#5b2a4a", "dark_ink": "#ffffff", "dark_sub": "#e6c9d8", "accent": "#f28c6b",
                "light": "#fbefe9", "ink": "#3d1c32", "sub": "#7a5a6b", "line": "#ecd3c7", "soft": "#77395f", "pop": "#f2c14e"},
    "housing": {"dark": "#2c4566", "dark_ink": "#ffffff", "dark_sub": "#c3cfdf", "accent": "#d6b27c",
                "light": "#eef1f5", "ink": "#1f3048", "sub": "#56657a", "line": "#cfd7e2", "soft": "#3d5b82", "pop": "#d6b27c"},
}


def art(kind, t):
    """표지에 들어가는 그림. 장식이므로 화면 읽기에서는 건너뛴다."""
    a, s, p, w = t["accent"], t["soft"], t["pop"], "#ffffff"
    head = '<svg viewBox="0 0 400 280" width="400" height="280" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">'
    if kind == "top5":  # 시상대와 별
        body = (f'<rect x="30" y="160" width="104" height="92" rx="10" fill="{s}"/>'
                f'<rect x="148" y="112" width="104" height="140" rx="10" fill="{a}"/>'
                f'<rect x="266" y="186" width="104" height="66" rx="10" fill="{s}"/>'
                f'<text x="82" y="222" font-size="44" font-weight="900" fill="{w}" text-anchor="middle" font-family="Noto Sans CJK KR">2</text>'
                f'<text x="200" y="196" font-size="56" font-weight="900" fill="{t["dark"]}" text-anchor="middle" font-family="Noto Sans CJK KR">1</text>'
                f'<text x="318" y="234" font-size="40" font-weight="900" fill="{w}" text-anchor="middle" font-family="Noto Sans CJK KR">3</text>'
                f'<polygon points="200,18 214,58 256,58 222,82 235,122 200,98 165,122 178,82 144,58 186,58" fill="{a}"/>'
                f'<circle cx="88" cy="84" r="9" fill="{p}"/><circle cx="318" cy="118" r="7" fill="{w}" opacity=".7"/>'
                f'<rect x="20" y="252" width="360" height="8" rx="4" fill="{w}" opacity=".25"/>')
    elif kind == "traffic":  # 버스와 도로
        body = (f'<rect x="10" y="236" width="380" height="30" rx="6" fill="{s}"/>'
                + "".join(f'<rect x="{x}" y="248" width="44" height="6" rx="3" fill="{w}" opacity=".6"/>' for x in (24, 104, 184, 264, 344 - 10))
                + f'<rect x="92" y="40" width="216" height="186" rx="26" fill="{a}"/>'
                f'<rect x="112" y="62" width="176" height="84" rx="12" fill="{w}" opacity=".92"/>'
                f'<rect x="112" y="158" width="176" height="14" rx="7" fill="{t["dark"]}" opacity=".35"/>'
                f'<circle cx="132" cy="196" r="12" fill="{w}"/><circle cx="268" cy="196" r="12" fill="{w}"/>'
                f'<rect x="170" y="186" width="60" height="20" rx="6" fill="{t["dark"]}" opacity=".35"/>'
                f'<rect x="112" y="218" width="34" height="26" rx="8" fill="{t["dark"]}"/><rect x="254" y="218" width="34" height="26" rx="8" fill="{t["dark"]}"/>'
                f'<rect x="180" y="24" width="40" height="18" rx="6" fill="{a}"/>'
                f'<circle cx="338" cy="80" r="26" fill="none" stroke="{w}" stroke-width="8" opacity=".8"/>'
                f'<path d="M338 64 v18 l12 8" stroke="{w}" stroke-width="7" fill="none" stroke-linecap="round" opacity=".8"/>')
    elif kind == "deadline":  # 달력과 체크
        cells = "".join(f'<rect x="{94 + c * 44}" y="{124 + r * 36}" width="34" height="26" rx="5" fill="{s if (r, c) != (1, 4) else p}"/>'
                        for r in range(3) for c in range(5))
        body = (f'<rect x="76" y="58" width="248" height="208" rx="20" fill="{w}"/>'
                f'<rect x="76" y="58" width="248" height="54" rx="20" fill="{a}"/><rect x="76" y="90" width="248" height="22" fill="{a}"/>'
                f'<rect x="120" y="36" width="14" height="44" rx="7" fill="{t["dark_sub"]}"/><rect x="266" y="36" width="14" height="44" rx="7" fill="{t["dark_sub"]}"/>'
                f'{cells}'
                f'<circle cx="320" cy="222" r="44" fill="{a}"/>'
                f'<path d="M300 222 l14 15 l26 -30" stroke="{t["dark"]}" stroke-width="10" fill="none" stroke-linecap="round" stroke-linejoin="round"/>')
    elif kind == "weekend":  # 깃발 줄, 풍선, 천막
        flags = "".join(f'<polygon points="{x},{y} {x + 34},{y + 4} {x + 14},{y + 40}" fill="{c}"/>'
                        for x, y, c in ((24, 34, a), (78, 44, p), (132, 50, w), (186, 52, a), (240, 50, p), (294, 44, w), (348, 34, a)))
        body = (f'<path d="M10 30 Q200 70 390 30" stroke="{t["dark_sub"]}" stroke-width="4" fill="none"/>{flags}'
                f'<polygon points="130,262 200,128 270,262" fill="{a}"/><polygon points="200,128 270,262 236,262" fill="{s}"/>'
                f'<polygon points="184,262 200,214 216,262" fill="{t["dark"]}"/>'
                f'<rect x="196" y="112" width="8" height="24" fill="{w}"/><polygon points="204,112 230,119 204,126" fill="{p}"/>'
                f'<ellipse cx="66" cy="150" rx="30" ry="36" fill="{p}"/><path d="M66 186 q-8 30 4 70" stroke="{w}" stroke-width="3" fill="none"/>'
                f'<ellipse cx="336" cy="138" rx="28" ry="34" fill="{w}" opacity=".85"/><path d="M336 172 q8 34 -4 82" stroke="{w}" stroke-width="3" fill="none"/>'
                f'<rect x="20" y="258" width="360" height="8" rx="4" fill="{w}" opacity=".25"/>')
    else:  # housing: 아파트 세 동과 해
        def tower(x, y, wd, ht, fill):
            wins = "".join(f'<rect x="{x + 14 + c * 24}" y="{y + 16 + r * 26}" width="14" height="14" rx="2" fill="{w}" opacity=".75"/>'
                           for r in range((ht - 24) // 26) for c in range((wd - 14) // 24))
            return f'<rect x="{x}" y="{y}" width="{wd}" height="{ht}" rx="8" fill="{fill}"/>{wins}'
        body = (f'<circle cx="322" cy="66" r="34" fill="{a}"/>'
                + tower(46, 104, 98, 156, s) + tower(152, 54, 110, 206, a) + tower(270, 132, 86, 128, s)
                + f'<rect x="20" y="256" width="360" height="10" rx="5" fill="{w}" opacity=".3"/>')
    return head + body + "</svg>"


def icon(name, fg, bg, size=132):
    """분야·교통 종류 아이콘. 둥근 배경 위 단순 도형 (직접 그림)."""
    w = "#ffffff"
    shapes = {
        # 분야
        "행정·정치": f'<rect x="34" y="52" width="60" height="8" rx="2" fill="{fg}"/><polygon points="30,52 64,32 98,52" fill="{fg}"/>'
                    + "".join(f'<rect x="{x}" y="62" width="8" height="28" fill="{fg}"/>' for x in (40, 54, 68, 82)) + f'<rect x="32" y="92" width="64" height="8" rx="2" fill="{fg}"/>',
        "경제·산업": f'<rect x="34" y="74" width="14" height="24" rx="3" fill="{fg}"/><rect x="56" y="58" width="14" height="40" rx="3" fill="{fg}"/><rect x="78" y="40" width="14" height="58" rx="3" fill="{fg}"/>'
                    f'<path d="M32 62 L58 44 L72 52 L96 30" stroke="{fg}" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>',
        "부동산·개발": f'<polygon points="30,62 64,34 98,62" fill="{fg}"/><rect x="38" y="60" width="52" height="38" rx="3" fill="{fg}"/><rect x="58" y="74" width="12" height="24" rx="2" fill="{bg}"/>',
        "교통": f'<rect x="36" y="34" width="56" height="54" rx="10" fill="{fg}"/><rect x="42" y="42" width="44" height="20" rx="4" fill="{bg}"/>'
               f'<circle cx="48" cy="76" r="5" fill="{bg}"/><circle cx="80" cy="76" r="5" fill="{bg}"/><rect x="40" y="88" width="10" height="10" rx="3" fill="{fg}"/><rect x="78" y="88" width="10" height="10" rx="3" fill="{fg}"/>',
        "사건·사고": f'<path d="M42 84 a22 22 0 0 1 44 0 z" fill="{fg}"/><rect x="34" y="84" width="60" height="12" rx="3" fill="{fg}"/>'
                    f'<path d="M64 30 v10 M40 40 l7 7 M88 40 l-7 7" stroke="{fg}" stroke-width="5" stroke-linecap="round"/>',
        "교육": f'<polygon points="64,36 100,52 64,68 28,52" fill="{fg}"/><path d="M44 60 v18 q20 12 40 0 v-18" fill="{fg}"/><path d="M96 54 v22" stroke="{fg}" stroke-width="4" stroke-linecap="round"/>',
        "문화·생활": f'<path d="M54 86 V42 L90 34 V78" stroke="{fg}" stroke-width="6" fill="none" stroke-linejoin="round"/><circle cx="46" cy="86" r="10" fill="{fg}"/><circle cx="82" cy="78" r="10" fill="{fg}"/>',
        # 교통 바뀌는 종류
        "노선": f'<circle cx="38" cy="44" r="9" fill="{fg}"/><circle cx="90" cy="86" r="9" fill="{fg}"/><path d="M38 44 H70 Q84 44 84 58 V64 Q84 72 76 72 H52 Q44 72 44 80 Q44 86 50 86 H90" stroke="{fg}" stroke-width="6" fill="none" stroke-dasharray="2 0"/>',
        "요금": f'<circle cx="64" cy="64" r="30" fill="{fg}"/><text x="64" y="77" font-size="36" font-weight="900" text-anchor="middle" fill="{bg}" font-family="Noto Sans CJK KR">₩</text>',
        "통제": f'<rect x="26" y="50" width="76" height="18" rx="4" fill="{fg}"/>' + "".join(f'<polygon points="{x},50 {x+12},50 {x+2},68 {x-10},68" fill="{bg}"/>' for x in (40, 62, 84))
               + f'<rect x="34" y="68" width="8" height="28" fill="{fg}"/><rect x="86" y="68" width="8" height="28" fill="{fg}"/>',
        "개통": f'<polygon points="44,98 56,36 72,36 84,98" fill="{fg}"/><path d="M64 44 v10 M64 64 v10 M64 84 v8" stroke="{bg}" stroke-width="4"/><path d="M90 30 v30" stroke="{fg}" stroke-width="4"/><polygon points="92,30 110,36 92,42" fill="{fg}"/>',
        "주차": f'<rect x="38" y="32" width="52" height="64" rx="10" fill="{fg}"/><text x="64" y="80" font-size="44" font-weight="900" text-anchor="middle" fill="{bg}" font-family="Noto Sans CJK KR">P</text>',
        "철도": f'<rect x="38" y="30" width="52" height="58" rx="12" fill="{fg}"/><rect x="45" y="40" width="38" height="18" rx="3" fill="{bg}"/><circle cx="52" cy="72" r="4" fill="{bg}"/><circle cx="76" cy="72" r="4" fill="{bg}"/>'
               f'<path d="M48 88 L40 100 M80 88 L88 100" stroke="{fg}" stroke-width="5" stroke-linecap="round"/>',
    }
    body = shapes.get(name, shapes["교통"])
    return (f'<svg viewBox="0 0 128 128" width="{size}" height="{size}" aria-hidden="true" xmlns="http://www.w3.org/2000/svg">'
            f'<rect width="128" height="128" rx="34" fill="{bg}"/>{body}</svg>')
