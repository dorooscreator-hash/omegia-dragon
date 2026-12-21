"""Safe sandbox website & code builder for Omegia Dragon."""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.database import log_audit, upsert_project_row


def _slugify(text: str) -> str:
    ascii_part = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    if ascii_part:
        return ascii_part[:36]
    # Arabic fallback: deterministic clean slug
    digest = abs(hash(text)) % 100000
    return f"site-{digest}"


def _detect_template(prompt: str) -> dict[str, Any]:
    p = prompt.lower()
    if any(k in p for k in ["مطعم", "كافيه", "أكل", "قهوة", "فطار", "restaurant", "cafe"]):
        return {
            "category": "مطعم وكافيه",
            "title": "مذاق النيل — مطعم وكافيه",
            "subtitle": "أطباق أصيلة معمولة بحب، وجلسة رايقة تليق بيك وبأصحابك.",
            "accent": "#d4a23b",
            "cta": "احجز طاولتك الآن",
            "features": [
                ("أكلات شرقية وغربية", "مكونات طازجة يوم بيوم وطعم لا يُنسى."),
                ("ركن قهوة مختصة", "إسبريسو وقهوة تركي ومشروبات باردة معمولة على أصولها."),
                ("حجز وتوصيل سريع", "تقدر تحجز مكانك أو تطلب أونلاين في ثواني."),
            ],
        }
    if any(k in p for k in ["متجر", "بيع", "تسوق", "ملابس", "منتجات", "store", "shop"]):
        return {
            "category": "متجر إلكتروني",
            "title": "متجر اومجيا — تسوّق بثقة",
            "subtitle": "أفضل المنتجات المختارة بعناية، شحن سريع لكل المحافظات، ودفع آمن.",
            "accent": "#1ea7ff",
            "cta": "تصفح العروض",
            "features": [
                ("تشكيلة حديثة", "منتجات أصلية مضمونة بتحديث أسبوعي."),
                ("شحن لجميع المحافظات", "توصيل سريع لحد باب البيت مع متابعة الطلب."),
                ("دعم فوري", "فريق خدمة عملاء شغال معاك على واتساب وتليجرام."),
            ],
        }
    if any(k in p for k in ["عيادة", "دكتور", "طبيب", "صحة", "حجز", "clinic", "doctor"]):
        return {
            "category": "عيادة وحجز مواعيد",
            "title": "مركز النخبة الطبي",
            "subtitle": "رعاية طبية شاملة وحجز مواعيد أونلاين بسهولة وبدون انتظار.",
            "accent": "#1ea7ff",
            "cta": "احجز كشفك",
            "features": [
                ("أطباء متخصصون", "خبرة كبيرة في كل التخصصات الطبية الأساسية."),
                ("حجز مسبق من الموبايل", "اختار المعاد المناسب ليك وهيجيلك تذكير تلقائي."),
                ("متابعة مستمرة", "استشارات ومتابعة بعد الكشف بكل راحة."),
            ],
        }
    return {
        "category": "منصة تكنولوجيا وذكاء اصطناعي",
        "title": "OMEGIA — اومجيا للتكنولوجيا",
        "subtitle": "اومجيا .. نحو مستقبل أذكى. نبني حلول ذكاء اصطناعي ومواقع وتطبيقات تخدم طموحك.",
        "accent": "#d4a23b",
        "cta": "ابدأ معنا الآن",
        "features": [
            ("ذكاء اصطناعي عملي", "وكيل ذكي يساعدك في شغلك اليومي ويشتغل معاك على واتساب وتليجرام."),
            ("مواقع وتطبيقات سريعة", "تصميم فخم وسرعة عالية ومناسب لكل الشاشات."),
            ("رؤية واضحة للمستقبل", "خطوة بخطوة من الفكرة لحد شركة تكنولوجيا كبيرة."),
        ],
    }


def _render_site_html(title: str, subtitle: str, category: str, cta: str, accent: str, features: list[tuple[str, str]], original_prompt: str) -> str:
    safe_title = html.escape(title)
    safe_subtitle = html.escape(subtitle)
    safe_cat = html.escape(category)
    safe_cta = html.escape(cta)
    safe_prompt = html.escape(original_prompt)

    cards_html = "\n".join(
        f"""
        <article class="card">
          <div class="card-index">0{i+1}</div>
          <h3>{html.escape(ft)}</h3>
          <p>{html.escape(fd)}</p>
        </article>"""
        for i, (ft, fd) in enumerate(features)
    )

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title}</title>
  <meta name="description" content="{safe_subtitle}" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --bg: #050a14;
      --surface: #0b1426;
      --line: rgba(255,255,255,0.09);
      --text: #f3f6fb;
      --muted: #98a6bd;
      --accent: {accent};
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: 'Cairo', system-ui, sans-serif;
      background: radial-gradient(circle at 20% 0%, rgba(30,167,255,0.12), transparent 40%), var(--bg);
      color: var(--text);
      line-height: 1.7;
      min-height: 100vh;
    }}
    .wrap {{ width: min(1080px, 92%); margin: 0 auto; }}
    header {{
      display: flex; align-items: center; justify-content: space-between;
      padding: 22px 0; border-bottom: 1px solid var(--line);
    }}
    .brand {{ font-weight: 800; font-size: 1.25rem; color: var(--accent); }}
    nav a {{ color: var(--muted); text-decoration: none; margin-right: 18px; font-size: 0.95rem; }}
    nav a:hover {{ color: var(--text); }}
    .hero {{ padding: 78px 0 60px; text-align: center; }}
    .tag {{ display: inline-block; color: var(--accent); font-size: 0.9rem; font-weight: 700; margin-bottom: 12px; }}
    h1 {{ font-size: clamp(2rem, 4.6vw, 3.3rem); font-weight: 800; line-height: 1.25; margin-bottom: 16px; }}
    .subtitle {{ color: var(--muted); max-width: 640px; margin: 0 auto 28px; font-size: 1.08rem; }}
    .btn {{
      display: inline-block; padding: 13px 28px; border-radius: 10px;
      background: var(--accent); color: #050a14; font-weight: 800;
      text-decoration: none; border: none; cursor: pointer; transition: transform .2s ease, opacity .2s ease;
    }}
    .btn:hover {{ transform: translateY(-2px); opacity: .94; }}
    .grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
      gap: 18px; margin: 28px 0 64px;
    }}
    .card {{
      background: var(--surface); border: 1px solid var(--line);
      border-radius: 14px; padding: 26px;
    }}
    .card-index {{ color: var(--accent); font-weight: 800; font-size: 0.95rem; margin-bottom: 8px; }}
    .card h3 {{ font-size: 1.15rem; margin-bottom: 8px; }}
    .card p {{ color: var(--muted); font-size: 0.95rem; }}
    .contact {{
      background: var(--surface); border: 1px solid var(--line);
      border-radius: 16px; padding: 32px; margin-bottom: 56px;
      display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 18px;
    }}
    .contact p {{ color: var(--muted); font-size: 0.95rem; }}
    footer {{
      border-top: 1px solid var(--line); padding: 24px 0 40px;
      text-align: center; color: var(--muted); font-size: 0.88rem;
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="brand">{safe_title}</div>
      <nav>
        <a href="#features">المميزات</a>
        <a href="#contact">تواصل معنا</a>
      </nav>
    </header>

    <section class="hero">
      <div class="tag">{safe_cat}</div>
      <h1>{safe_title}</h1>
      <p class="subtitle">{safe_subtitle}</p>
      <a class="btn" href="#contact">{safe_cta}</a>
    </section>

    <section id="features" class="grid">
      {cards_html}
    </section>

    <section id="contact" class="contact">
      <div>
        <h2>جاهز تبدأ معانا؟</h2>
        <p>الموقع ده اتبنى تلقائياً بواسطة <strong>Omegia Dragon</strong> بناءً على طلبك: «{safe_prompt}»</p>
      </div>
      <button class="btn" onclick="alert('تم استلام طلبك! تقدر تربط النموذج ده بواتساب أو تليجرام من اومجيا دراجون.')">{safe_cta}</button>
    </section>

    <footer>
      صُنع بواسطة <strong>OMEGIA · اومجيا دراجون</strong> — اومجيا .. نحو مستقبل أذكى
    </footer>
  </div>
</body>
</html>
"""


def build_website(
    prompt: str,
    title: str | None = None,
    custom_html: str | None = None,
    channel: str = "web",
    actor: str = "agent",
) -> dict[str, Any]:
    """Create a sandboxed website safely and register it in SQLite."""
    settings = get_settings()
    tpl = _detect_template(prompt)
    site_title = (title or tpl["title"]).strip()
    slug = _slugify(site_title if site_title.isascii() else prompt)

    project_dir = (settings.sandbox_dir / slug).resolve()
    sandbox_root = settings.sandbox_dir.resolve()
    if sandbox_root not in project_dir.parents and project_dir != sandbox_root:
        raise ValueError("Invalid sandbox path")

    project_dir.mkdir(parents=True, exist_ok=True)
    html_content = custom_html or _render_site_html(
        title=site_title,
        subtitle=tpl["subtitle"],
        category=tpl["category"],
        cta=tpl["cta"],
        accent=tpl["accent"],
        features=tpl["features"],
        original_prompt=prompt,
    )

    index_file = project_dir / "index.html"
    index_file.write_text(html_content, encoding="utf-8")

    readme_file = project_dir / "README.txt"
    readme_file.write_text(
        f"Project: {site_title}\nPrompt: {prompt}\nBuilt by: Omegia Dragon\n",
        encoding="utf-8",
    )

    row = upsert_project_row(
        slug=slug,
        title=site_title,
        description=prompt,
        files=["index.html", "README.txt"],
        entry_file="index.html",
    )
    log_audit(channel, actor, "build_website", f"Built project {slug}: {site_title}")
    return row


def read_project_file(slug: str, filename: str) -> str:
    settings = get_settings()
    sandbox_root = settings.sandbox_dir.resolve()
    target = (sandbox_root / slug / filename).resolve()
    if sandbox_root not in target.parents:
        raise ValueError("Access outside sandbox is blocked")
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(filename)
    return target.read_text(encoding="utf-8")
