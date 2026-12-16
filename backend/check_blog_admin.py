"""Browser smoke test. Run uv run --locked --with playwright python check_blog_admin.py."""
from pathlib import Path
import secrets
import sys
import tempfile
import threading

from flask import send_file
from playwright.sync_api import sync_playwright, expect
from werkzeug.serving import make_server

from app.auth_schema import initialize_auth
from app.services.auth import register
from app.services.rbac import bootstrap_admin

BLOG = Path(__file__).resolve().parents[1] / "gellow-blogpage"
sys.path.insert(0, str(BLOG))
from blog_auth import create_blog_app


def exercise(page, origin, password):
    page.goto(origin+"/account")
    page.locator("#identity").fill("manager")
    page.locator("#password").fill(password)
    page.locator("#submitBtn").click()
    page.locator("#admin-link").click()
    expect(page.locator("h1")).to_have_text("用户管理")
    search = page.get_by_role("searchbox")
    search.fill("reader")
    page.get_by_role("button", name="搜索", exact=True).click()
    expect(page.locator(".member")).to_have_count(1)
    page.locator(".member").click()
    expect(page.locator("#name")).to_have_text("reader")
    page.get_by_role("button", name="禁用账号").click()
    page.locator("#cancel").click()
    expect(page.locator("#state")).to_have_text("已启用")
    for action, selector, result in [
        ("授予笔记读者","#rights","阅读受保护笔记"),
        ("移除笔记读者","#rights","仅基础访问"),
        ("禁用账号","#state","已禁用"),
        ("启用账号","#state","已启用"),
        ("授予管理员","#rights","分配角色"),
        ("移除管理员","#rights","仅基础访问"),
    ]:
        page.get_by_role("button",name=action,exact=True).click()
        page.locator("#confirm").click()
        expect(page.locator("#message")).to_contain_text(action+"成功")
        expect(page.locator(selector)).to_contain_text(result)
    page.set_viewport_size({"width":375,"height":730})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.locator("#reset").click()
    expect(page.locator(".member")).to_have_count(2)
    page.locator(".member").filter(has_text="manager").click()
    expect(page.locator("#actions")).to_contain_text("不能修改自己的角色")
    print("Blog account -> admin -> search, roles, status and narrow layout OK")


def main(run_case=exercise, seed=None):
    with tempfile.TemporaryDirectory() as folder:
        app = create_blog_app(dict(SECRET_KEY=secrets.token_hex(32),DB_ENGINE="sqlite",
                                   SESSION_COOKIE_SECURE=False,DATABASE=str(Path(folder)/"demo.db")))
        app.add_url_rule("/account","account",lambda: send_file(BLOG/"account.html"))
        password=secrets.token_urlsafe(25)
        with app.app_context():
            initialize_auth()
            admin=register("manager","manager@example.com",password)
            register("reader","reader@example.com",password)
            assert bootstrap_admin(admin["id"],admin["email"],password)
            if seed:
                seed(Path(folder), admin["id"])
        with make_server("127.0.0.1",0,app) as server, sync_playwright() as pw:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                browser=pw.chromium.launch(channel="chrome",headless=True)
                page=browser.new_page()
                page.set_default_timeout(4500)
                run_case(page,f"http://127.0.0.1:{server.server_port}",password)
                browser.close()
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
