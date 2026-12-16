from check_blog_admin import main, expect


def exercise(page, origin, password):
    page.goto(origin+"/account")
    page.locator("#identity").fill("manager")
    page.locator("#password").fill(password)
    page.locator("#submitBtn").click()
    page.locator("#admin-link").click()
    page.get_by_text("文章管理").click()
    page.locator("#md").set_input_files(dict(name="sample.md",mimeType="text/plain",buffer=b"## Markdown test"))
    expect(page.locator("#title")).to_have_value("sample")
    page.locator("#slug").fill("sample")
    page.locator("#audience").select_option("selected")
    page.locator("#search").fill("reader")
    page.locator("#matches button").click()
    page.locator("#files").set_input_files(dict(name="file.txt",mimeType="text/plain",buffer=b"sample"))
    page.locator("#draft").click()
    expect(page.locator("#message")).to_have_text("已保存")
    page.set_viewport_size({"width":375,"height":760})
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.locator("#publish").click()
    page.get_by_text("阅读已发布版本").click()
    expect(page.locator("article h2")).to_have_text("Markdown test")
    expect(page.locator("aside a")).to_have_text("file.txt")
    print("Editor import, selected reader, attachment, draft, mobile and publish OK")


if __name__ == "__main__":
    main(exercise)
