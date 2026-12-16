"""Browser integration using synthetic files in a disposable directory."""
from base64 import b64decode
from playwright.sync_api import expect
from check_blog_admin import main
from app.note_schema import add_note


def seed(folder, uid):
    md = folder / "private.md"
    md.write_text("## Only readers\n\n![sample](sample.png)", encoding="utf8")
    asset = folder / "sample.png"
    asset.write_bytes(b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII="))
    add_note(uid, "sample", "示例笔记", True, md, [asset])


def exercise(page, origin, password):
    page.set_viewport_size({"width":375,"height":760})
    page.goto(origin+"/account")
    page.locator("#identity").fill("manager")
    page.locator("#password").fill(password)
    page.locator("#submitBtn").click()
    page.locator("#notes-link").click()
    page.get_by_text("示例笔记").click()
    expect(page.locator("article h2")).to_have_text("Only readers")
    assert page.locator("img").evaluate("e=>e.naturalWidth") == 1
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    file = page.locator("img").get_attribute("src")
    detail = page.url
    page.goto(origin+"/account")
    page.locator("#logout").click()
    expect(page.locator("#identity")).to_be_visible()
    for path in (detail, origin+file):
        response = page.request.get(path)
        assert response.status == 404 and b"Only readers" not in response.body()
        assert "no-store" in response.headers["cache-control"]
    print("Private feed, Markdown, image, narrow layout and logout OK")


if __name__ == "__main__":
    main(exercise, seed)
