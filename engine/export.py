"""Chart/table export: PNG (kaleido -> playwright fallback), HTML, CSV/XLSX."""
import os, tempfile
from pathlib import Path

def fig_to_png(fig, path, scale=2, width=1100):
    path = str(path)
    try:
        fig.write_image(path, scale=scale, width=width); return path
    except Exception as e1:
        try:
            from playwright.sync_api import sync_playwright
            html = fig.to_html(include_plotlyjs=True, full_html=True, config={"displayModeBar": False})
            with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False) as f: f.write(html); tmp = f.name
            with sync_playwright() as p:
                b = p.chromium.launch(); pg = b.new_page(viewport={"width": width, "height": int(fig.layout.height or 460) + 20}, device_scale_factor=scale)
                pg.goto("file://" + tmp); pg.wait_for_timeout(700); pg.screenshot(path=path, full_page=True); b.close()
            os.unlink(tmp); return path
        except Exception as e2:
            raise RuntimeError(f"PNG export failed (kaleido: {str(e1)[:80]}; playwright: {str(e2)[:80]}). To save the chart as a picture, hover over it in the chat and click the camera icon.")

def fig_to_html(fig, path):
    fig.write_html(str(path), include_plotlyjs=True, full_html=True, config={"displaylogo": False}); return str(path)

def df_to_file(df, path, fmt="csv"):
    if fmt == "xlsx": df.to_excel(path, index=False)
    else: df.to_csv(path, index=False)
    return str(path)
