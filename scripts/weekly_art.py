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
